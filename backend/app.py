
from flask import Flask, request, jsonify, render_template
from flask_socketio import SocketIO
import json, os, uuid, threading, time

DATA_FILE = os.path.join(os.path.dirname(__file__), "data", "sample_data.json")

app = Flask(__name__, template_folder=os.path.join(os.path.dirname(__file__), "..", "frontend"),
            static_folder=os.path.join(os.path.dirname(__file__), "..", "frontend"))
app.config['SECRET_KEY'] = 'secret'
socketio = SocketIO(app, cors_allowed_origins='*')

lock=threading.Lock()

def read_data():
    with lock:
        with open(DATA_FILE,'r',encoding='utf-8') as f:
            return json.load(f)

def write_data(data):
    with lock:
        with open(DATA_FILE,'w',encoding='utf-8') as f:
            json.dump(data,f,indent=2,ensure_ascii=False)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/login',methods=['POST'])
def login():
    payload=request.json
    data=read_data()
    for u in data['users']:
        if u['username']==payload['username'] and u['password']==payload['password']:
            token=str(uuid.uuid4())
            u['token']=token
            write_data(data)
            return jsonify(ok=True,token=token,user=u)
    return jsonify(ok=False,error="Credenciais inválidas"),401

def auth():
    token=request.headers.get("Authorization","").replace("Bearer ","")
    if not token: return None
    data=read_data()
    for u in data["users"]:
        if u.get("token")==token:
            return u
    return None

@app.route('/api/tickets',methods=['GET','POST'])
def tickets():
    user=auth()
    if not user: return jsonify(ok=False,error="unauthorized"),401
    data=read_data()
    if request.method=="GET":
        return jsonify(ok=True,tickets=data["tickets"])
    p=request.json
    t={"id":str(uuid.uuid4()),"title":p["title"],"description":p["description"],
       "priority":p.get("priority","Normal"),"status":"Aberto","assigned_to":None,
       "created_by":user["id"],
       "history":[{"action":"Criado","by":user["name"],"time":int(time.time())}]}
    data["tickets"].insert(0,t)
    write_data(data)
    socketio.emit("ticket_updated",{"ticket":t},broadcast=True)
    return jsonify(ok=True,ticket=t)

@app.route('/api/tickets/<id>/close',methods=['POST'])
def close(id):
    user=auth()
    if not user: return jsonify(ok=False),401
    data=read_data()
    for t in data['tickets']:
        if t['id']==id:
            t['status']="Fechado"
            t['history'].append({"action":"Fechado","by":user["name"],"time":int(time.time())})
            write_data(data)
            socketio.emit("ticket_updated",{"ticket":t},broadcast=True)
            return jsonify(ok=True)
    return jsonify(ok=False),404

if __name__=="__main__":
    port=int(os.environ.get("PORT",5000))
    socketio.run(app,host="0.0.0.0",port=port,debug=False,allow_unsafe_werkzeug=True)
