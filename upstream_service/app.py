import os
from flask import Flask, jsonify, request
import time

app = Flask(__name__)
port = int(os.environ.get("PORT", 5001))

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "healthy"}), 200

@app.route('/<path:path>', methods=['GET', 'POST', 'PUT', 'DELETE', 'PATCH'])
def catch_all(path):
    # Simulate some behavior based on path
    if "fail" in path:
        return jsonify({"error": "Internal Server Error from upstream"}), 500
    if "slow" in path:
        time.sleep(2)
        return jsonify({"message": "Slow response successful", "path": path}), 200
        
    return jsonify({
        "message": f"Upstream proxy successful for path: {path}",
        "method": request.method,
        "headers": dict(request.headers),
        "args": request.args,
    }), 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=port)
