"""Запуск на ноутбуке докладчика. Раздаётся только архив, собранный для Linux."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import fcntl, hashlib, io, secrets, shutil, socket, struct, sys, tempfile, webbrowser
from pathlib import Path
import qrcode
from qrcode.image.svg import SvgPathImage

def networks():
    ips=[]
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        for _,n in socket.if_nameindex():
            try:
                raw=fcntl.ioctl(s.fileno(),0x8915,struct.pack('256s',n.encode()[:15]))
                ip=socket.inet_ntoa(raw[20:24])
                if ip.startswith(('10.','192.168.')) or (ip.startswith('172.') and 16<=int(ip.split('.')[1])<=31):
                    ips.append((n,ip))
            except OSError:
                continue
    return sorted(ips,key=lambda pair:not pair[0].startswith(('wl','en','eth')))

def serve(ip,archive,port=0):
    route='/'+secrets.token_urlsafe(9)+'/ClinicInfo-Linux.zip'
    class Send(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def do_GET(self):
            if self.path!=route:
                self.send_error(404)
                return
            try:
                with archive.open('rb') as data:
                    self.send_response(200)
                    self.send_header('Content-Type','application/zip')
                    self.send_header('Content-Disposition','attachment; filename="ClinicInfo-Linux.zip"')
                    self.send_header('Content-Length',str(archive.stat().st_size))
                    self.end_headers()
                    shutil.copyfileobj(data,self.wfile,1024*256)
            except (BrokenPipeError,ConnectionResetError):
                return
    class Server(ThreadingHTTPServer):
        request_queue_size=48
    server=Server((ip,port),Send)
    return server,'http://'+ip+':'+str(server.server_port)+route

def page(url):
    buf=io.BytesIO()
    qrcode.make(url,image_factory=SvgPathImage).save(buf)
    svg=buf.getvalue().decode()
    return f'''<!doctype html><html lang="ru"><meta charset="utf-8"><title>Клиники</title>
<style>body{{margin:3vh 0;text-align:center;font:3vh sans-serif;color:#153538}}h1{{margin:0;color:#006555;font-size:5vh}}
svg{{width:66vh;height:66vh;display:block;margin:auto}}a{{color:#006555}}p{{margin:2vh}}</style>
<h1>Скачать программу для Linux</h1><p>Подключитесь к той же сети, что и докладчик</p>
{svg[svg.index('<svg'):]}<a href="{url}">{url}</a>
<p>Распакуйте архив и запустите программу ClinicInfo</p></html>'''

def main():
    archive=Path(sys.argv[0]).resolve().with_name('ClinicInfo-Linux.zip')
    if not archive.is_file() or archive.is_symlink() or hashlib.sha256(archive.read_bytes()).hexdigest()!=EXPECTED:
        sys.exit('Поместите рядом исходный архив сборки для Linux из комплекта.')
    addresses=networks()
    if not addresses:
        sys.exit('Подключите ноутбук к локальной сети или точке доступа и повторите запуск.')
    for i,(iface,ip) in enumerate(addresses,1): print(i,iface,ip)
    choice=input('Номер сетевого подключения [1]  ').strip() if len(addresses)>1 else '1'
    if not choice: choice='1'
    if not choice.isdigit() or not 1<=int(choice)<=len(addresses):sys.exit('Нет такого подключения.')
    server,url=serve(addresses[int(choice)-1][1],archive)
    with tempfile.TemporaryDirectory() as td,server:
        card=Path(td)/'qr.html'
        card.write_text(page(url),'utf8')
        print('Ссылка на сборку',url,flush=True)
        print('Страница для показа',card.as_uri(),flush=True)
        print('Чтобы завершить раздачу, нажмите Ctrl+C.',flush=True)
        webbrowser.open(card.as_uri())
        try:server.serve_forever()
        except KeyboardInterrupt:pass
if __name__=='__main__':
    EXPECTED='SHA256_OF_BUILD'
    main()

