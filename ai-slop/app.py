"""Local-only first-pass UI. Do not register this app in the production server."""
from pathlib import Path
import importlib.util
from flask import Flask, render_template, request

spec = importlib.util.spec_from_file_location('first_pass_calculations', Path(__file__).with_name('calculations.py'))
calcs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(calcs)
app = Flask(__name__, template_folder=str(Path(__file__).parent))


@app.get('/')
def index():
    principal = request.args.get('principal', 10000)
    months = request.args.get('months', 12)
    rate = request.args.get('rate', 12)
    payment = calcs.monthly_payment(principal, rate, months)
    return render_template('index.html', principal=principal, months=months, rate=rate, payment=payment)


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5002)
