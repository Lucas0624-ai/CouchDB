import base64
import json
import sys
import urllib.request
import urllib.error

BASE = "http://localhost:5984"
DB = "campo"
USER = "admin"
PASSWORD = "password"
AUTH = base64.b64encode(f"{USER}:{PASSWORD}".encode()).decode()

INCIDENCIAS = [
    {"_id": "inc-001", "titulo": "El proyector no enciende", "zona": "norte", "estado": "abierta", "aula": "N-10"},
    {"_id": "inc-002", "titulo": "La puerta no cierra",      "zona": "norte", "estado": "abierta", "aula": "N-11"},
    {"_id": "inc-003", "titulo": "Falta de luz",             "zona": "sur",   "estado": "abierta", "aula": "S-02"},
    {"_id": "inc-004", "titulo": "Aire acondicionado roto",  "zona": "norte", "estado": "cerrada", "aula": "N-05"},
]

def req(method, url, data=None):
    if data is not None:
        body = json.dumps(data).encode()
    else:
        None
    headers = {
        "Authorization": f"Basic {AUTH}",
        "Content-Type": "application/json"
    }
    r = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        raw = e.read().decode(errors="replace") or ""
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"error": e.reason, "raw": raw[:200]}
    except Exception as e:
        return None, {"error": str(e)}

def step(msg):
    print(f"\n=== {msg} ===")

def ensure_db():
    code, data = req("PUT", f"{BASE}/{DB}")
    if code == 201:
        print(f"creada")
    elif code == 412:
        print(f"ya existe")
    else:
        print(f"{code}: {data}")

def load_docs():
    lista = []
    for i in INCIDENCIAS:
        code, data = req("GET", f"{BASE}/{DB}/{i['_id']}")
        item = dict(i)
        if code == 200:
            item['_rev'] = data['_rev']
        lista.append(item)
    code2, data2 = req("POST", f"{BASE}/{DB}/{i['_bulk_docs']}", {"docs": lista})
    print(f"{code2}")
    if isinstance(data2, list):
        for row in data2:
            if row.get("error"):
                print(f"{row.get('id')}: {row.get('error')}")
    else:
        return []

def reset():
    step("reiniciar")
    code, data = req("GET", BASE + "/")
    if code != 200:
        print("No se puede conectar con CouchDB.", data)
        return
    ensure_db()
    load_docs()
    print("\nReiniciar: inc-001 = abierta / N-10; se puede demostrar.")


def main():
    step("si connectar ?")
    code, data = req("GET", BASE + "/")
    if code != 200:
        print("No se puede conectar con CouchDB.", data)
        return
    print("Conectar con exito.")

    step("1 Preparacion")
    ensure_db()
    load_docs()

    step("2 Get locs")
    code2, data2 = req("GET", f"{BASE}/{DB}/inc-001")
    rev = data2.get('_rev')
    print(f'_rev={rev}')
    print(f"_id = {data2['_id']}, zona = {data2['zona']}, estado = {data2['estado']}, aula = {data2['aula']}")

    step("3 Modificar aula N-12")
    docs3 = dict(data2)
    docs3['aula'] = 'N-12'
    code3, data3 = req("PUT", f"{BASE}/{DB}/inc-001", docs3)
    print(f'{code3}, {str(data3)[:100]}')

    step("4 Modificar aula N-99")
    docs4 = dict(data2)
    docs4['aula'] = 'N-99'
    code4, data4 = req("PUT", f"{BASE}/{DB}/inc-001", docs4)
    print(f'{code4}, {str(data4)[:100]}')
    if code4 == 409:
        print('409 conflict')

    step("5 Get dict")
    code5, data5 = req("GET", f"{BASE}/{DB}/inc-001")
    if data5['aula'] == 'N-12':
        print("step 4 fallo")
    else:
        print(f"_id = {data5['_id']}, _rev = {data5['_rev']}, estado = {data5['estado']}, aula = {data5['aula']}")

    step("6 Crear el indice")
    indice = {
        "index": {"fields": ["zona", "estado"]},
        "ddoc": "por-zona-estado",
        "name": "por-zona-estado",
        "type": "json"
    }
    code6, data6 = req("POST", f"{BASE}/{DB}/_indice", indice)
    print(f"{code6}, {str(data6)[:100]}")

    step("7 Buscar")
    docs7 = {
        "selector" : {"zona": "norte", "estado": "abierta"},
        "field" : ["_id", "estado"]
    }
    code7, data7 = req("POST", f"{BASE}/{DB}/_find", docs7)
    print(f"{code7}, {str(data7)[:100]}")
    documentacion = data7.get('docs', [])
    for i in documentacion:
        print(f"{i.get('_id')}, {i.get('estado')}")

    step("8 Validar")
    code8, data8 = req("POST", f"{BASE}/{DB}/_explain")
    print(f"{code8}, {str(data8)[:100]}")
    ddoc = data8.get('index', {}).get('ddoc')
    name = data8.get('index', {}).get('name')
    if not ddoc.starswith('_all'):
        print("El indice esta en vigors.")
        print(f"indice: {ddoc}, {name}")


    step("9 Reiniciar")
    load_docs()
    code9, data9 = req("GET", f"{BASE}/{DB}/inc-001")
    print(f"inc-001 ha iniciado: aula={data9['aula']}, estado={data9['estado']}")
    

if __name__ == "__main__":
    if "--reset" in sys.argv:
        step("Reset")
        code, data = req("GET", BASE + "/")
        if code != 200:
            print("No se puede conectar con CouchDB.", data)
        else:
            ensure_db()
            load_docs()
            print("\nCon exito")
    else:
        main()
