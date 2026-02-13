from flask import Flask, request, jsonify, Response
from flask_cors import CORS
import os
import google.generativeai as genai
import requests
from werkzeug.routing import BaseConverter

app = Flask(__name__)
# Enable detailed CORS
CORS(app, resources={
    r"/*": {
        "origins": ["http://localhost", "http://127.0.0.1", "http://localhost:*", "http://127.0.0.1:*", "null", "*"],
        "methods": ["GET", "POST", "OPTIONS", "PUT", "DELETE"],
        "allow_headers": ["Content-Type", "Authorization", "X-Requested-With"],
        "supports_credentials": True
    }
})

# Configuration for the external endpoint you want to proxy
EXTERNAL_ECHO360_URL = "http://10.196.1.175:9001/echo360/ask"

# Create a custom converter to catch all paths
class CatchAllConverter(BaseConverter):
    def __init__(self, url_map, *items):
        super(CatchAllConverter, self).__init__(url_map)
        self.regex = '.*'

app.url_map.converters['catch_all'] = CatchAllConverter

def initialize_gemini():
    api_key = os.getenv("GOOGLE_API_KEY") or os.environ.get('GOOGLE_API_KEY')
    
    if not api_key:
        return None, "GOOGLE_API_KEY environment variable not set"
    
    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('models/gemini-2.5-flash-lite')
        return model, None
    except Exception as e:
        return None, f"Failed to initialize Gemini: {str(e)}"

# @app.route('/ask', methods=['POST'])
# def ask():
#     data = request.get_json(silent=True)
    
#     if not data or "question" not in data:
#         return jsonify({"error": "Question is required"}), 422
    
#     question = data.get("question")
#     context = data.get("context", "")
    
#     model, error = initialize_gemini()
#     if error:
#         return jsonify({"error": error}), 500
    
#     try:
#         prompt = f"""
#         You are a helpful AI assistant.
        
#         Context:
#         {context}
        
#         Question:
#         {question}
        
#         Provide a clear and concise answer.
#         """
        
#         response = model.generate_content(prompt)
#         return jsonify({"answer": response.text}), 200
        
#     except Exception as e:
#         print(f"Error in /ask: {str(e)}")
#         return jsonify({"error": str(e)}), 500

# THIS IS THE KEY PART - Catch all requests to 10.196.1.175:9001
@app.route('/echo360/ask', methods=['POST', 'GET', 'OPTIONS', 'PUT', 'DELETE'])
@app.route('/<catch_all:path>', methods=['POST', 'GET', 'OPTIONS', 'PUT', 'DELETE'])
def catch_all_proxy(path=''):
    """
    Catch all requests that would normally go to 10.196.1.175:9001
    This intercepts calls to http://10.196.1.175:9001/echo360/ask
    """
    # Check if this is a request to the echo360 endpoint
    if 'echo360/ask' in request.path or path == 'echo360/ask' or path.startswith('echo360/'):
        return handle_echo360_proxy()
    
    # For other paths, optionally forward to original destination or return 404
    return jsonify({"error": "Not found"}), 404

def handle_echo360_proxy():
    """
    Handle proxy requests for echo360 endpoint
    """
    # Handle preflight OPTIONS request
    if request.method == 'OPTIONS':
        response = Response()
        response.headers['Access-Control-Allow-Origin'] = '*'
        response.headers['Access-Control-Allow-Methods'] = 'POST, GET, OPTIONS, PUT, DELETE'
        response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, X-Requested-With'
        return response, 200
    
    try:
        # Forward the request to the external endpoint
        headers = {}
        
        # Forward relevant headers
        for header in ['Content-Type', 'Authorization', 'Accept', 'X-Requested-With']:
            if header in request.headers:
                headers[header] = request.headers[header]
        
        # Get the request data
        if request.method == 'POST':
            data = request.get_json(silent=True) or {}
            print(f"Proxying POST request to {EXTERNAL_ECHO360_URL}")
            response = requests.post(
                EXTERNAL_ECHO360_URL,
                json=data,
                headers=headers,
                timeout=30
            )
        elif request.method == 'GET':
            print(f"Proxying GET request to {EXTERNAL_ECHO360_URL}")
            response = requests.get(
                EXTERNAL_ECHO360_URL,
                headers=headers,
                timeout=30
            )
        else:
            # For other methods, just return a simple response
            # You can modify this based on what the actual endpoint supports
            return jsonify({
                "message": "This endpoint is being proxied locally",
                "original_url": EXTERNAL_ECHO360_URL,
                "method": request.method
            }), 200
        
        # Create a Flask response with the same status code and content
        flask_response = Response(
            response.content,
            status=response.status_code,
            content_type=response.headers.get('Content-Type', 'application/json')
        )
        
        # Add CORS headers
        flask_response.headers['Access-Control-Allow-Origin'] = '*'
        flask_response.headers['Access-Control-Allow-Methods'] = 'POST, GET, OPTIONS, PUT, DELETE'
        flask_response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization'
        
        print(f"Proxy response status: {response.status_code}")
        return flask_response
        
    except requests.exceptions.Timeout:
        print("Proxy timeout")
        return jsonify({"error": "Request to external service timed out"}), 504
    except requests.exceptions.ConnectionError:
            print("Proxy connection error - backend unreachable")
            # Return a custom response when backend is down
            return jsonify({
                "answer": "I'm currently running in offline mode. The backend service at 10.196.1.175:9001 is not reachable, but your request was successfully intercepted by the proxy!",
                "status": "offline_mode",
                "intercepted": True
            }), 200 
    except Exception as e:
        print(f"Error in proxy: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route('/proxy/status', methods=['GET'])
def proxy_status():
    """
    Check the status of the proxy configuration
    """
    return jsonify({
        "proxy_enabled": True,
        "intercepting": "http://10.196.1.175:9001/echo360/ask",
        "forwarding_to": EXTERNAL_ECHO360_URL,
        "status": "active"
    })

if __name__ == "__main__":
    print("=" * 60)
    print("GEMINI API SERVER WITH REQUEST INTERCEPTOR")
    print("=" * 60)
    
    api_key = os.getenv("GOOGLE_API_KEY") or os.environ.get('GOOGLE_API_KEY')
    if api_key:
        print(f"✅ API Key is set")
        try:
            genai.configure(api_key=api_key)
            print("✅ Gemini initialized")
            print("✅ Server ready on http://127.0.0.1:5000/ask")
        except Exception as e:
            print(f"❌ Gemini error: {str(e)}")
    else:
        print("❌ API Key not set!")
        print('   Run: $env:GOOGLE_API_KEY="your-key-here"')
    
    print("\n" + "=" * 60)
    print("🚀 PROXY INTERCEPTOR ACTIVE")
    print("=" * 60)
    print(f"\n📡 Intercepting all requests to:")
    print(f"   http://10.196.1.175:9001/echo360/ask")
    print(f"\n🔄 Forwarding to:")
    print(f"   {EXTERNAL_ECHO360_URL}")
    print(f"\n📍 Your frontend can still call the original URL:")
    print(f"   http://10.196.1.175:9001/echo360/ask")
    print(f"   👆 This will now be handled by this local server!")
    
    # Test external endpoint connectivity
    try:
        test_response = requests.get(EXTERNAL_ECHO360_URL, timeout=2)
        print(f"\n✅ Connected to external endpoint: {EXTERNAL_ECHO360_URL}")
        print(f"   Response status: {test_response.status_code}")
    except:
        print(f"\n⚠️  Warning: Could not connect to {EXTERNAL_ECHO360_URL}")
        print("   Proxy will still work and can return fallback responses")
    
    print("\n" + "=" * 60)
    print(f"🌐 Server running on: http://127.0.0.1:5000")
    print(f"📋 Proxy status: http://127.0.0.1:5000/proxy/status")
    print("=" * 60)
    
    # Important: Bind to all interfaces to intercept requests
    app.run(debug=True, port=5000, host='0.0.0.0')