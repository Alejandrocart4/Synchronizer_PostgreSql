from flask import Flask, render_template, jsonify, request
from pathlib import Path
from datetime import datetime
import subprocess
import json
import os

app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
STATUS_FILE = BASE_DIR / "dashboard" / "sync_status.json"

SYNC_IN_SCRIPT = BASE_DIR / "sync" / "sync_in.py"
SYNC_OUT_SCRIPT = BASE_DIR / "sync" / "sync_out.py"


def ensure_status_file():
    if not STATUS_FILE.exists():
        initial_data = {
            "last_sync_in": None,
            "last_sync_out": None,
            "status_in": "No ejecutado",
            "status_out": "No ejecutado",
            "last_logs": []
        }
        save_status(initial_data)


def load_status():
    ensure_status_file()
    with open(STATUS_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def save_status(data):
    with open(STATUS_FILE, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)


def add_log(message, log_type="info"):
    data = load_status()
    data["last_logs"].insert(0, {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "type": log_type,
        "message": message
    })

    data["last_logs"] = data["last_logs"][:50]
    save_status(data)


def run_script(script_path, sync_type):
    data = load_status()

    if not script_path.exists():
        error_message = f"No se encontró el script: {script_path.name}"
        add_log(error_message, "error")

        if sync_type == "in":
            data["status_in"] = "Error"
            data["last_sync_in"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        else:
            data["status_out"] = "Error"
            data["last_sync_out"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        save_status(data)
        return {
            "success": False,
            "output": error_message
        }

    try:
        result = subprocess.run(
            ["python", str(script_path)],
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )

        output = result.stdout.strip()
        error_output = result.stderr.strip()

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if sync_type == "in":
            data["last_sync_in"] = now_str
        else:
            data["last_sync_out"] = now_str

        if result.returncode == 0:
            if sync_type == "in":
                data["status_in"] = "Éxito"
            else:
                data["status_out"] = "Éxito"

            add_log(
                f"Sync-{sync_type.upper()} ejecutado correctamente.\n{output}",
                "success"
            )
            save_status(data)

            return {
                "success": True,
                "output": output if output else "Proceso ejecutado correctamente."
            }

        else:
            if sync_type == "in":
                data["status_in"] = "Error"
            else:
                data["status_out"] = "Error"

            full_error = error_output if error_output else "El proceso terminó con error."
            add_log(
                f"Error en Sync-{sync_type.upper()}.\n{full_error}",
                "error"
            )
            save_status(data)

            return {
                "success": False,
                "output": full_error
            }

    except Exception as ex:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if sync_type == "in":
            data["last_sync_in"] = now_str
            data["status_in"] = "Error"
        else:
            data["last_sync_out"] = now_str
            data["status_out"] = "Error"

        save_status(data)
        add_log(f"Excepción ejecutando Sync-{sync_type.upper()}: {str(ex)}", "error")

        return {
            "success": False,
            "output": str(ex)
        }


@app.route("/")
def index():
    status_data = load_status()
    return render_template("index.html", status=status_data)


@app.route("/run-sync-in", methods=["POST"])
def run_sync_in():
    result = run_script(SYNC_IN_SCRIPT, "in")
    return jsonify(result)


@app.route("/run-sync-out", methods=["POST"])
def run_sync_out():
    result = run_script(SYNC_OUT_SCRIPT, "out")
    return jsonify(result)


@app.route("/status", methods=["GET"])
def get_status():
    return jsonify(load_status())


if __name__ == "__main__":
    ensure_status_file()
    app.run(debug=True, host="127.0.0.1", port=5000)