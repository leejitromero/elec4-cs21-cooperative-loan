"""Production WSGI server that runs on Windows and Linux."""
import os
from waitress import serve
from app import app

if __name__ == '__main__':
    serve(app, host='0.0.0.0', port=int(os.getenv('PORT', '5001')), threads=4)
