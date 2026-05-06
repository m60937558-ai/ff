from flask import Flask, request, jsonify
import requests
from requests.adapters import HTTPAdapter
import urllib3
import time
import threading

# SSL Handshake warning hide korar jonno
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

app = Flask(__name__)

# Session pooling for connection reuse (Retry bad deya hoyeche speed-er jonno)
session = requests.Session()
adapter = HTTPAdapter(pool_connections=50, pool_maxsize=100) # Pool size barano hoyeche
session.mount("http://", adapter)
session.mount("https://", adapter)

# Cache with timeout
cache = {}
cache_lock = threading.Lock()

def get_cached(key, ttl=5):
    with cache_lock:
        if key in cache:
            data, timestamp = cache[key]
            if time.time() - timestamp < ttl:
                return data
    return None

def set_cache(key, data):
    with cache_lock:
        cache[key] = (data, time.time())

def check_player_info_fast(target_id):
    # Check cache first (Ekhane response time 0.001s asbe)
    cached = get_cached(target_id)
    if cached:
        return cached
    
    cookies = {
        '_ga': 'GA1.1.2123120599.1674510784',
        '_fbp': 'fb.1.1674510785537.363500115',
        '_ga_7JZFJ14B0B': 'GS1.1.1674510784.1.1.1674510789.0.0.0',
        'source': 'mb',
        'region': 'MA',
        'language': 'ar',
        '_ga_TVZ1LG7BEB': 'GS1.1.1674930050.3.1.1674930171.0.0.0',
        'datadome': '6h5F5cx_GpbuNtAkftMpDjsbLcL3op_5W5Z-npxeT_qcEe_7pvil2EuJ6l~JlYDxEALeyvKTz3~LyC1opQgdP~7~UDJ0jYcP5p20IQlT3aBEIKDYLH~cqdfXnnR6FAL0',
        'session_key': 'efwfzwesi9ui8drux4pmqix4cosane0y',
    }

    headers = {
        'Accept-Language': 'en-US,en;q=0.9',
        'Connection': 'keep-alive',
        'Origin': 'https://shop2game.com',
        'Referer': 'https://shop2game.com/app/100067/idlogin',
        'User-Agent': 'Mozilla/5.0 (Linux; Android 11; Redmi Note 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/107.0.0.0 Mobile Safari/537.36',
        'accept': 'application/json',
        'content-type': 'application/json',
        'sec-ch-ua': '"Chromium";v="107", "Not=A?Brand";v="24"',
        'sec-ch-ua-mobile': '?1',
        'sec-ch-ua-platform': '"Android"',
        'x-datadome-clientid': '6h5F5cx_GpbuNtAkftMpDjsbLcL3op_5W5Z-npxeT_qcEe_7pvil2EuJ6l~JlYDxEALeyvKTz3~LyC1opQgdP~7~UDJ0jYcP5p20IQlT3aBEIKDYLH~cqdfXnnR6FAL0',
    }

    json_data = {
        'app_id': 100067,
        'login_id': target_id,
        'app_server_id': 0,
    }

    try:
        # SUPER FAST TWEAK: verify=False removes SSL handshake time
        res = session.post(
            'https://shop2game.com/api/auth/player_id_login', 
            cookies=cookies, 
            headers=headers, 
            json=json_data, 
            timeout=1.5, 
            verify=False 
        )

        if res.status_code != 200:
            result = {"error": "ID NOT FOUND"}
            set_cache(target_id, result)
            return result
            
        data = res.json()
        nickname = data.get('nickname')
        
        if not nickname:
            result = {"error": "ID NOT FOUND"}
        else:
            result = {"nickname": nickname}
        
        set_cache(target_id, result)
        return result

    except requests.exceptions.RequestException as e:
        result = {"error": "TIMEOUT_OR_NETWORK_ERROR"}
        # Amra error cache korbo na, jate porer bar sathe sathe abar try korte pare
        return result

@app.route('/nickname', methods=['GET'])
def get_nickname():
    uid = request.args.get('uid')
    if not uid:
        return jsonify({"error": "UID parameter is required"}), 400
    
    start_time = time.time()
    result = check_player_info_fast(uid)
    response_time = (time.time() - start_time) * 1000
    
    # Fast JSON response
    response = jsonify(result)
    response.headers['X-Response-Time-Ms'] = str(int(response_time))
    
    if "error" in result:
        return response, 404
    return response

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "ok", "cache_size": len(cache)})

@app.route('/clear_cache', methods=['POST'])
def clear_cache():
    with cache_lock:
        cache.clear()
    return jsonify({"status": "cache cleared"})

if __name__ == '__main__':
    # Flask er default server development er jonno thik ache, kintu ashol speed pete production e Gunicorn use korben
    app.run(host='0.0.0.0', port=5000, threaded=True, debug=False)
