"""Provider protocol adapters and editable, model-specific narrative defaults."""
import json, os, re, urllib.request, urllib.error, urllib.parse

PROVIDERS={
 'codex': ('Codex · 当前登录','', '','结构检查只在后台做。消除验收腔，不让角色逐条汇报任务进展。'),
 'openai': ('OpenAI','https://api.openai.com/v1/chat/completions','OPENAI_API_KEY','让每场戏有未说出口的诉求。删掉先概括再逐层举例的对称结构。'),
 'claude': ('Claude','https://api.anthropic.com/v1/messages','ANTHROPIC_API_KEY','收紧叙述距离。优先保留一个改变关系的动作，删掉替人物总结情绪的句子。'),
 'gemini': ('Gemini','https://generativelanguage.googleapis.com/v1beta/models/','GEMINI_API_KEY','长上下文里先复核人物视角和上一章最后动作，删去镜头说明，人物不共享作者知识。'),
 'deepseek': ('DeepSeek','https://api.deepseek.com/chat/completions','DEEPSEEK_API_KEY','把推演留在幕后，人物只按自己听到和看到的情况行动。去掉推理清单与重复惊叹。'),
 'kimi': ('Kimi','https://api.moonshot.cn/v1/chat/completions','MOONSHOT_API_KEY','回看最早未兑现的选择，保留因果但不用回忆概述前情。让亲疏关系改变称谓和语气。'),
 'qwen': ('通义千问','https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions','DASHSCOPE_API_KEY','区别年龄、职业和地域用语，避免人人说金句。只留有作用的口语停顿。'),
 'glm': ('智谱 GLM','https://open.bigmodel.cn/api/paas/v4/chat/completions','ZHIPU_API_KEY','检查动作能否连续完成，删去段尾同义解释，禁止为反转临时发明能力。'),
 'grok': ('Grok','https://api.x.ai/v1/chat/completions','XAI_API_KEY','尖锐对话要符合利害，少用流行梗和强行抖机灵。'),
 'ollama': ('Ollama · 本机','http://127.0.0.1:11434/api/chat','','优先守住视角、事实和情节结果，使用简洁自然的句子。'),
 'compatible': ('其他兼容模型',os.getenv('SHIYE_CHAT_URL',''),'SHIYE_CHAT_KEY','先满足指定角色与承接条件，文中不输出思考、字段名、提纲或操作说明。')
}

# Short planning suggestions are independent of prose editing instructions.
PLANNING={
 'codex':'核对情节能否自然发生，删掉为了让每栏都有内容而硬塞的事。',
 'openai':'检查过度对称的起承转合，留住人物临时改变主意带来的后果。',
 'gemini':'先分清读者想保留的内容和举例，别把所有背景都扩成支线。',
 'claude':'看看漂亮的概括背后，能否说清是谁做了哪件事。',
 'deepseek':'保留能改变人物处境的因果，省去逐步推演和论证口吻。',
 'kimi':'沿着读者感兴趣的关系梳理跨卷变化，避免中段只是重复前情。',
 'qwen':'检查几个人是否都在替同一个观点说话，给他们不同的眼前打算。',
 'glm':'从人物能知道的事往前想，看看有没有借巧合或降智硬转弯。',
 'grok':'检查笑点或狠话有没有盖过人物本来的处境。',
 'ollama':'先想清一条能说完整的主线，按需添加人物和支线。',
 'compatible':'按读者的偏好决定故事轻重，避免把题材标签当情节。'
}

def hint(config,enabled,planning):
    provider=config['provider']
    if provider=='compatible':
        model=config['model'].lower()
        provider=next((k for k in PLANNING if k in model),'openai' if 'gpt' in model else provider)
    built_in=PLANNING[provider] if planning else PROVIDERS[provider][3]
    return '\n'.join(filter(None,[built_in if enabled else '',config.get('tip')]))

def available():
    return {k:dict(name=v[0],tip=v[3],planning=PLANNING[k],env=v[2],ready=bool(v[1] and (not v[2] or os.getenv(v[2])))) for k,v in PROVIDERS.items()}

def request_parts(config,prompt,schema):
    provider=config['provider']
    model=config['model'].strip()
    _,url,env,_=PROVIDERS[provider]
    key=os.getenv(env,'') if env else ''
    if not url or not model or (env and not key):
        raise ValueError('请先填写模型 ID 并配置对应环境变量。')
    u=urllib.parse.urlsplit(url)
    if u.scheme!='https' and not (u.scheme=='http' and u.hostname in ('localhost','127.0.0.1','::1')):
        raise ValueError('自定义 API 仅允许 HTTPS 或本机地址。')
    headers={'Content-Type':'application/json'}
    messages=[dict(role='user',content=prompt)]
    if provider=='claude':
        headers.update({'x-api-key':key,'anthropic-version':'2023-06-01'})
        data=dict(model=model,max_tokens=12000,messages=messages,tools=[dict(name='novel',description='返回创作结果',input_schema=schema)],tool_choice={'type':'tool','name':'novel'})
    elif provider=='gemini':
        headers['x-goog-api-key']=key
        url+=urllib.parse.quote(model,safe='')+':generateContent'
        data=dict(contents=[dict(parts=[dict(text=prompt)])],generationConfig=dict(responseMimeType='application/json',responseJsonSchema=schema))
    elif provider=='ollama':
        data=dict(model=model,messages=messages,stream=False,format=schema,options={'num_ctx':32768})
    else:
        headers['Authorization']='Bearer '+key
        data=dict(model=model,messages=messages)
        if provider=='openai':
            data['response_format']=dict(type='json_schema',json_schema=dict(name='novel',strict=True,schema=schema))
        else:
            messages[0]['content']+='\n严格只返回符合本 JSON Schema 的对象，不得包含代码围栏或思考内容。\n'+json.dumps(schema,ensure_ascii=False)
            if provider=='deepseek':
                data['response_format']={'type':'json_object'}
    return urllib.request.Request(url,data=json.dumps(data).encode(),headers=headers)

class Direct(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def call(config,prompt,schema):
    req=request_parts(config,prompt,schema)
    try:
        with urllib.request.build_opener(Direct).open(req,timeout=360) as response:
            item=json.load(response)
        p=config['provider']
        if p=='claude':
            return next(x['input'] for x in item['content'] if x['type']=='tool_use')
        if p=='gemini':
            raw=''.join(x.get('text','') for x in item['candidates'][0]['content']['parts'] if not x.get('thought'))
        elif p=='ollama':
            raw=item['message']['content']
        else:
            raw=item['choices'][0]['message']['content']
        return json.loads(re.sub(r'^\s*```(?:json)?\s*|\s*```\s*$','',raw).strip())
    except urllib.error.HTTPError as e:
        raise ValueError(f'模型接口返回 HTTP {e.code}，请核对密钥、模型 ID 和服务额度。')
    except (OSError, ValueError,KeyError,IndexError,TypeError,StopIteration,AttributeError):
        raise ValueError('模型连接失败或返回格式不符，原有内容保留。')
