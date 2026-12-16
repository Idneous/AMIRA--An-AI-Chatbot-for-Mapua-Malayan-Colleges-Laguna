"""Serve the existing AMIRA API, chat widget, and staff dashboard together.
Run: python -m uvicorn frontend_app:app --host 127.0.0.1 --port 8000
"""
from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from app import app

FRONTEND = Path(__file__).resolve().parent / 'frontend'
app.mount('/widget-assets', StaticFiles(directory=FRONTEND), name='widget-assets')

@app.get('/widget', include_in_schema=False)
def widget():
    return FileResponse(FRONTEND / 'index.html', headers={
        'Cache-Control': 'no-store',
        'Content-Security-Policy': "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'self'",
        'X-Content-Type-Options': 'nosniff',
        'Referrer-Policy': 'same-origin',
    })

STAFF = Path(__file__).resolve().parent / 'staff'
app.mount('/staff-assets', StaticFiles(directory=STAFF), name='staff-assets')

@app.get('/staff', include_in_schema=False)
def staff_dashboard():
    # This is only a public shell; every data request requires X-Admin-Key.
    return FileResponse(STAFF / 'index.html', headers={
        'Cache-Control': 'no-store',
        'Content-Security-Policy': "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'",
        'X-Content-Type-Options': 'nosniff',
        'Referrer-Policy': 'no-referrer',
    })

@app.middleware('http')
async def staff_no_cache(request, call_next):
    response = await call_next(request)
    if request.url.path == '/staff' or request.url.path.startswith('/admin/'):
        response.headers['Cache-Control'] = 'no-store'
    return response
