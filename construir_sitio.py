#!/usr/bin/env python3
"""Del archivo completo salen las dos piezas del sitio.

    index.html   el mismo archivo, pero sin el banco de fotos adentro
    fotos.zip    el banco, servido al lado

La página lee el banco de ahí cuando no lo lleva embebido, así que al arreglar algo
del código solo viaja el index.html y el navegador reusa las fotos que ya tiene.
La copia suelta no cambia: esa sigue llevando todo adentro y anda sin internet.

De paso sella la fecha de compilación, que se ve en el encabezado: así se sabe de un
vistazo si lo que está abierto en el navegador es lo último o una copia en caché.
"""
import base64, datetime, hashlib, io, json, os, sys, zipfile, zoneinfo

FUENTE = '/mnt/user-data/outputs/generador-piezas-promo.html'
DESTINO = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/pilas'

MARCA = "const FOTOS_B64 = '"
SELLO = "const VERSION_APP = '"
MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']

s = io.open(FUENTE, encoding='utf-8').read()

ahora = datetime.datetime.now(zoneinfo.ZoneInfo('America/Guayaquil'))
sello = '%d %s %s' % (ahora.day, MESES[ahora.month - 1], ahora.strftime('%H:%M'))
a = s.index(SELLO) + len(SELLO)
b = s.index("'", a)
s = s[:a] + sello + s[b:]
io.open(FUENTE, 'w', encoding='utf-8').write(s)

i = s.index(MARCA) + len(MARCA)
j = s.index("';", i)
b64 = s[i:j]
assert b64, 'el archivo fuente no trae el banco embebido'

zip_bytes = base64.b64decode(b64)
assert zip_bytes[:2] == b'PK', 'el banco no parece un zip'

os.makedirs(DESTINO, exist_ok=True)
io.open(os.path.join(DESTINO, 'fotos.zip'), 'wb').write(zip_bytes)

liviano = s[:i] + s[j:]
# Cada foto va también suelta, con la huella de su contenido como nombre: la página baja solo las que usa
lista = {}
carpeta = os.path.join(DESTINO, 'fotos')
os.makedirs(carpeta, exist_ok=True)
with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
    for n in z.namelist():
        if n.endswith('/'):
            continue
        datos = z.read(n)
        huella = hashlib.sha1(datos).hexdigest()[:16]
        lista[n.rsplit('.', 1)[0]] = huella
        f = os.path.join(carpeta, huella + '.webp')
        if not os.path.exists(f):
            io.open(f, 'wb').write(datos)
for n in os.listdir(carpeta):
    if n[:-5] not in set(lista.values()):
        os.remove(os.path.join(carpeta, n))
assert liviano.count('const FOTOS_LISTA = {}, FOTOS_PESO = 0;') == 1
liviano = liviano.replace('const FOTOS_LISTA = {}, FOTOS_PESO = 0;', 'const FOTOS_LISTA = ' + json.dumps(lista, ensure_ascii=False, separators=(',', ':')) + ', FOTOS_PESO = %d;' % len(zip_bytes))
# Las imágenes de "Novedades" también viajan aparte: en el sitio son archivos sueltos
NOV = 'const NOVEDADES_IMG = '
a = liviano.index(NOV) + len(NOV)
b = liviano.index(';\n', a)
imagenes = json.loads(liviano[a:b])
# novedades viejas que ya no se usan
for d, _, fs in os.walk(os.path.join(DESTINO, 'novedades')):
    for n in fs:
        if os.path.relpath(os.path.join(d, n), DESTINO).replace(os.sep, '/') not in imagenes:
            os.remove(os.path.join(d, n))
for ruta, datos in imagenes.items():
    assert ruta.startswith('novedades/') and '..' not in ruta
    f = os.path.join(DESTINO, ruta)
    os.makedirs(os.path.dirname(f), exist_ok=True)
    io.open(f, 'wb').write(base64.b64decode(datos))
liviano = liviano[:a] + '{}' + liviano[b:]
# Las plantillas de cada campaña: archivos sueltos con su huella como nombre. Se baja solo la campaña elegida
import re
carpeta = os.path.join(DESTINO, 'plantillas')
os.makedirs(carpeta, exist_ok=True)
puestas = {}
def suelta(m):
    puestas[m.group(1)] = base64.b64decode(m.group(2))
    return ''
liviano = re.sub(r'<script type="text/plain" data-camp="([0-9a-f]{16}\.\w+)">([A-Za-z0-9+/=]*)</script>\n', suelta, liviano)
assert puestas and liviano.count('text/plain" data-camp="') == 1, 'quedaron plantillas dentro del index'
for n, datos in puestas.items():
    f = os.path.join(carpeta, n)
    if not os.path.exists(f):
        io.open(f, 'wb').write(datos)
for n in os.listdir(carpeta):
    if n not in puestas:
        os.remove(os.path.join(carpeta, n))
io.open(os.path.join(DESTINO, 'index.html'), 'w', encoding='utf-8').write(liviano)

mb = lambda n: n / 1048576
print('completo     %6.2f MB  (la copia suelta, sin cambios)' % mb(len(s.encode())))
print('index.html   %6.2f MB  (lo que baja el equipo al abrir el link)' % mb(len(liviano.encode())))
print('fotos.zip    %6.2f MB  (respaldo; la página usa las fotos sueltas)' % mb(len(zip_bytes)))
print('sellada como: %s' % sello)
