from flask import Flask, render_template, request, jsonify
import subprocess
import os
import tempfile

app = Flask(__name__)

def run(cmd):
    return subprocess.check_output(cmd, shell=True).decode()

def containers():
    data = run("docker ps --format '{{.Names}}'")
    return data.splitlines()

@app.route("/")
def home():
    return render_template("ide.html", containers=containers())

@app.route("/tree")
def tree():

    container=request.args.get("c")
    path=request.args.get("p","/")

    cmd=f"docker exec {container} ls -lah {path}"

    try:
        out=run(cmd)
    except:
        return jsonify([])

    lines=out.splitlines()[1:]

    result=[]

    for l in lines:

        parts=l.split()

        name=parts[-1]

        if name in [".",".."]:
            continue

        typ="file"

        if l.startswith("d"):
            typ="dir"

        result.append({
            "name":name,
            "type":typ,
            "path":path.rstrip("/")+"/"+name
        })

    return jsonify(result)

@app.route("/read")
def read():

    c=request.args.get("c")
    p=request.args.get("p")

    try:
        data=run(f"docker exec {c} cat '{p}'")
    except:
        data=""

    return data

@app.route("/save",methods=["POST"])
def save():

    c=request.json["container"]
    p=request.json["path"]
    content=request.json["content"]

    tmp=tempfile.NamedTemporaryFile(delete=False)

    tmp.write(content.encode())
    tmp.close()

    os.system(f"docker cp {tmp.name} {c}:{p}")

    return "ok"

app.run(host="0.0.0.0",port=6127)