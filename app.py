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

def get_docker_stats():
    # ดึง Format: Status | Image
    raw_data = run("docker ps -a --format '{{.Status}}|{{.Image}}'")
    lines = raw_data.strip().splitlines()
    
    stats = {"total": len(lines), "up": 0, "down": 0, "restarting": 0}
    images = []

    for line in lines:
        status, image = line.split('|')
        if "Up" in status:
            stats["up"] += 1
            images.append(image) # เก็บเฉพาะ Image ที่ออนไลน์ (Up)
        elif "Restarting" in status:
            stats["restarting"] += 1
        else:
            stats["down"] += 1
            
    return stats, list(set(images)) # ใช้ set เพื่อไม่ให้ชื่อ Image ซ้ำกัน

@app.route("/")
def home():
    stats, online_images = get_docker_stats()
    return render_template("ide.html", 
                           containers=containers(), 
                           stats=stats, 
                           online_images=online_images)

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

@app.route("/new_file", methods=["POST"])
def new_file():
    try:
        c = request.json["container"]
        p = request.json["path"] # เช่น /var/www/html/index.php
        
        # สร้างไฟล์ว่างๆ ใน Container
        subprocess.run(f'docker exec {c} touch "{p}"', shell=True, check=True)
        return jsonify({"status": "ok", "message": "สร้างไฟล์สำเร็จ"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/save", methods=["POST"])
def save():
    tmp_path = None
    try:
        c = request.json["container"]
        p = request.json["path"]
        content = request.json["content"]

        # 1. สร้างไฟล์ชั่วคราว
        with tempfile.NamedTemporaryFile(mode='wb', delete=False) as tmp:
            tmp.write(content.encode('utf-8'))
            tmp_path = tmp.name

        # 2. Copy เข้า Container (ครอบ " " กัน Path มีช่องว่าง)
        subprocess.run(f'docker cp "{tmp_path}" "{c}":"{p}"', shell=True, check=True)
        
        return jsonify({"status": "ok"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        # 3. ลบไฟล์ Temp ทิ้งเสมอไม่ว่าจะสำเร็จหรือไม่
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)
            
@app.route("/restart", methods=["POST"])
def restart_container():
    try:
        c = request.json.get("container")
        if not c:
            return jsonify({"status": "error", "message": "ไม่ได้ระบุชื่อคอนเทนเนอร์"}), 400

        # ตรวจสอบว่า Container นี้มีอยู่จริงๆ (เพื่อความปลอดภัย)
        check_list = run("docker ps --format '{{.Names}}'").splitlines()
        if c not in check_list:
            return jsonify({"status": "error", "message": f"ไม่พบคอนเทนเนอร์ชื่อ {c}"}), 404

        # สั่ง restart เฉพาะตัวที่ระบุ
        subprocess.run(f'docker restart "{c}"', shell=True, check=True)
        return jsonify({"status": "ok"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

app.run(host="0.0.0.0",port=6127)