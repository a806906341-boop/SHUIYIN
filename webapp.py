from flask import Flask, send_from_directory, request, jsonify
import os
from watermark_remover import process_folder, OCRUnavailableError


app = Flask(__name__, static_folder="static", static_url_path="/static")


@app.get("/")
def index_page():
    return send_from_directory(app.static_folder, "index.html")


@app.post("/process")
def process_api():
    data = request.get_json(force=True) or {}
    folder_path = data.get("folder_path", "").strip()
    if not folder_path:
        return jsonify({"ok": False, "error": "请提供文件夹路径"}), 400
    try:
        result = process_folder(folder_path)
        return jsonify({"ok": True, **result})
    except OCRUnavailableError as e:
        return jsonify({"ok": False, "error": str(e)}), 500
    except FileNotFoundError as e:
        return jsonify({"ok": False, "error": str(e)}), 404
    except Exception as e:
        return jsonify({"ok": False, "error": f"未知错误: {e}"}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    app.run(host="127.0.0.1", port=port, debug=True)