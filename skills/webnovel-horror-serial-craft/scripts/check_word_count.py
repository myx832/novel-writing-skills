"""UTF-8. First nonblank line is the title. Counts Unicode code points."""
import unicodedata


def count(text):
    title, _, body = text.lstrip('\ufeff \t\r\n').partition('\n')
    return dict(title=title.strip(), han=sum(
        c == '〇' or unicodedata.name(c, '').startswith(('CJK UNIFIED IDEOGRAPH-', 'CJK COMPATIBILITY IDEOGRAPH-'))
        for c in body), visible=sum(not c.isspace() for c in body))


if __name__ == '__main__':
    from pathlib import Path
    import sys
    for name in sys.argv[1:]:
        print(name, count(Path(name).read_text(encoding='utf-8')))
