import Cocoa
import WebKit

final class Studio: NSObject, NSApplicationDelegate, WKScriptMessageHandler, WKNavigationDelegate {
    let service = Process()
    var window:NSWindow!
    var web:WKWebView!
    var origin:URL?
    func applicationDidFinishLaunching(_ notification: Notification) {
        let menu = NSMenu()
        let appMenu = menu.addItem(withTitle:"拾页",action:nil,keyEquivalent:"")
        appMenu.submenu=NSMenu(title:"拾页")
        appMenu.submenu?.addItem(withTitle:"退出拾页",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
        let edit = menu.addItem(withTitle:"编辑",action:nil,keyEquivalent:"")
        edit.submenu=NSMenu(title:"编辑")
        for (name,action,key) in [("撤销","undo:","z"),("重做","redo:","Z"),("剪切","cut:","x"),("复制","copy:","c"),("粘贴","paste:","v"),("全选","selectAll:","a")] {
            edit.submenu?.addItem(withTitle:name,action:Selector(action),keyEquivalent:key)
        }
        NSApp.mainMenu=menu
        let rect=NSRect(x:0,y:0,width:1180,height:820)
        window=NSWindow(contentRect:rect,styleMask:[.titled,.resizable,.closable,.miniaturizable],backing:.buffered,defer:false)
        window.minSize=NSSize(width:660,height:520)
        window.title="拾页 · 私人小说工坊"
        let config=WKWebViewConfiguration()
        config.userContentController.add(self,name:"save")
        web=WKWebView(frame:rect,configuration:config)
        web.navigationDelegate=self
        window.contentView=web
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        let pipe=Pipe()
        service.executableURL=URL(fileURLWithPath:"/usr/bin/python3")
        service.arguments=["-B",Bundle.main.resourceURL!.appendingPathComponent("studio.py").path,"--native"]
        service.standardOutput=pipe
        service.standardError=FileHandle.nullDevice
        do { try service.run() } catch { failure(); return }
        DispatchQueue.global().async {
            let d=pipe.fileHandleForReading.availableData
            DispatchQueue.main.async {
                guard let line=String(data:d,encoding:.utf8)?.trimmingCharacters(in:.whitespacesAndNewlines), let url=URL(string:line),url.host=="127.0.0.1" else { self.failure();return }
                self.origin=url
                self.web.load(URLRequest(url:url))
            }
        }
    }
    func failure(){
        let alert=NSAlert()
        alert.messageText="未能启动拾页"
        alert.informativeText="请检查 Python 3.9+ 与技能目录。若已从终端启动，请使用原窗口。"
        alert.runModal()
        NSApp.terminate(nil)
    }
    func webView(_ webView:WKWebView,decidePolicyFor action:WKNavigationAction,decisionHandler:@escaping(WKNavigationActionPolicy)->Void){
        let url=action.request.url
        decisionHandler(url?.scheme=="http" && url?.host=="127.0.0.1" && url?.port==origin?.port ? .allow : .cancel)
    }
    func userContentController(_ controller:WKUserContentController,didReceive message:WKScriptMessage){
        guard message.frameInfo.isMainFrame,let obj=message.body as? [String:String],let name=obj["filename"],let data=obj["output"] else{return}
        let dialog=NSSavePanel()
        dialog.nameFieldStringValue=(name as NSString).lastPathComponent
        dialog.beginSheetModal(for:window){result in
            if result == .OK, let url=dialog.url {
                do {try data.write(to:url,atomically:true,encoding:.utf8)}
                catch {NSAlert(error:error).runModal()}
            }
        }
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool {true}
    func applicationWillTerminate(_ notification:Notification){if service.isRunning{service.terminate()}}
}
let app=NSApplication.shared
let delegate=Studio()
app.delegate=delegate
app.setActivationPolicy(.regular)
app.run()
