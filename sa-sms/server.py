from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
from html import unescape
from datetime import datetime, timezone
import json, os, re, time, threading
SOURCE = 'https://receive-smss.live/sms/sa'
cache = None
lock = threading.Lock()
def numbers():
    global cache
    with lock:
        if cache and time.monotonic()-cache[0]<60:
            return cache[1]
        with urlopen(Request(SOURCE, headers={'User-Agent':'SA-SMS-Directory/1.0'}), timeout=12) as response:
            page=response.read(3000000).decode('utf-8','replace')
        out=[]
        for part in page.split('<li data-number-card=')[1:]:
            chunk=part.split('</li>',1)[0]
            m=re.search(r'href="/sms/sa/(9665\d{8})"',chunk)
            if not m: continue
            rel=re.search(r'<time[^>]*>([^<]*)</time>',chunk)
            count=re.search(r'data-sms-observed-24h="(\d+)"',chunk)
            out.append({'number':'+'+m.group(1),'last_sms_text':unescape(rel.group(1)).strip() if rel else '', 'count_24h':int(count.group(1)) if count else None})
        if not out and 'data-number-card' not in page:
            raise ValueError('Source unavailable or changed')
        data={'numbers':out,'updated':datetime.now(timezone.utc).isoformat()}
        cache=(time.monotonic(),data)
        return data
PAGE='''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SA SMS | دليل الأرقام السعودية</title><style>
*{box-sizing:border-box}body{margin:0;background:#101722;color:#eef3fa;font:16px system-ui,sans-serif}main{max-width:1000px;margin:auto;padding:24px 18px}header{display:flex;align-items:center;justify-content:space-between;gap:12px}h1{font-size:25px;margin:0}h2{font-size:20px}small,p{color:#aab9ca;line-height:1.65}.tag{color:#6fe3b4;border:1px solid #335b54;border-radius:20px;padding:7px 12px;white-space:nowrap}.hero,.notice{background:#1b2838;border:1px solid #34465b;border-radius:18px;padding:20px;margin:24px 0}.stats,.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:12px}.grid{grid-template-columns:repeat(auto-fit,minmax(240px,1fr))}.stat,article{background:#192333;border:1px solid #314055;padding:18px;border-radius:15px}.stat strong{display:block;font-size:25px;margin-top:8px}article b{font-size:21px;direction:ltr;display:block;text-align:right}.controls{display:flex;flex-wrap:wrap;gap:10px}input,button{font:inherit;color:inherit;border:1px solid #3b4f65;border-radius:12px;padding:13px;background:#1b2838}input{flex:1;min-width:160px}button{cursor:pointer}button.primary{background:#60dbaf;color:#10251e;border:0;font-weight:bold}button:disabled{opacity:.5}.notice{font-size:14px;color:#b5c6d8}footer{color:#9badc0;font-size:13px}</style></head><body><main><header><div><h1>دليل الأرقام السعودية</h1><small>SA SMS · لوحة ويب</small></div><span class="tag">+966</span></header><section class="hero"><h2>تصفح الأرقام المتاحة</h2><p>استعراض القائمة العامة والبحث ونسخ الأرقام، دون عرض محتويات الرسائل.</p></section><div class="stats"><div class="stat"><small>عدد الأرقام</small><strong id="count">—</strong></div><div class="stat"><small>آخر تحديث</small><strong id="updated">—</strong></div></div><h2>قائمة الأرقام</h2><div class="controls"><input id="search" type="search" placeholder="ابحث عن رقم..." aria-label="البحث عن رقم"><button id="refresh" class="primary">تحديث القائمة</button></div><p id="status" role="status" aria-live="polite"></p><section id="grid" class="grid"></section><div class="notice">الأرقام العامة مشتركة. لا تستخدمها لاستقبال معلومات سرية أو للوصول إلى حسابات الآخرين. لا تعرض هذه الواجهة الرسائل أو رموز التحقق.</div><footer>مصدر القائمة: receive-smss.live · البيانات تعتمد على إتاحة المصدر.</footer></main><script>
const $=id=>document.getElementById(id);let rows=[];
function el(tag,text){const e=document.createElement(tag);e.textContent=text;return e;}
function render(){const q=$('search').value.replace(/[^0-9]/g,'');const list=rows.filter(r=>r.number.includes(q));$('count').textContent=list.length;$('grid').replaceChildren();for(const r of list){const a=el('article','');a.append(el('b',r.number),el('p','نشاط آخر 24 ساعة: '+(r.count_24h??'—')),el('p','آخر نشاط: '+(r.last_sms_text||'—')));const b=el('button','نسخ الرقم');b.onclick=async()=>{try{await navigator.clipboard.writeText(r.number);$('status').textContent='تم نسخ الرقم'}catch{$('status').textContent=r.number}};a.append(b);$('grid').append(a)}}
async function refresh(){const b=$('refresh');b.disabled=true;$('status').textContent='جاري جلب القائمة…';try{const res=await fetch('/api/numbers',{cache:'no-store'});const d=await res.json();if(!res.ok)throw Error(d.error);rows=d.numbers;$('updated').textContent=new Date(d.updated).toLocaleTimeString('ar-SA',{hour:'2-digit',minute:'2-digit'});render();$('status').textContent=rows.length?'تم تحديث القائمة':'لا توجد أرقام متاحة حاليًا'}catch(e){$('status').textContent='تعذر تحديث القائمة. قد يكون المصدر غير متاح.'}finally{b.disabled=false}}
$('search').addEventListener('input',render);$('refresh').onclick=refresh;refresh();
</script></body></html>'''
class Handler(BaseHTTPRequestHandler):
    def send(self,body,typ,status=200):
        self.send_response(status)
        self.send_header('Content-Type',typ)
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)
    def do_HEAD(self):
        self.do_GET()
    def do_GET(self):
        path = urlsplit(self.path).path
        if path in ('/', '/index.html'):
            self.send(PAGE.encode(),'text/html; charset=utf-8')
        elif path=='/healthz':
            self.send(b'OK','text/plain')
        elif path=='/api/numbers':
            try:
                self.send(json.dumps(numbers(),ensure_ascii=False).encode(),'application/json; charset=utf-8')
            except Exception:
                self.send(json.dumps({'error':'تعذر الوصول إلى المصدر'},ensure_ascii=False).encode(),'application/json; charset=utf-8',502)
        else:
            self.send(b'Not found','text/plain',404)
if __name__=='__main__':
    ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','10000'))),Handler).serve_forever()
