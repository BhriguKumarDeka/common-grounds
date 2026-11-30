#!/usr/bin/env python
"""
Local Production Server for Common Grounds on Windows
Runs Waitress WSGI with production settings and WhiteNoise static asset serving.
"""
import os
import sys

def run_prod():
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.production"
    os.environ.setdefault("LOCAL_PROD_DEMO", "1")
    
    print("=" * 70)
    print("  COMMON GROUNDS - LOCAL PRODUCTION WSGI RUNNER (WAITRESS)")
    print("  Serving on http://127.0.0.1:8000")
    print("  Environment: DEBUG=False, Static: WhiteNoise Manifest")
    print("=" * 70)
    
    try:
        import django
        django.setup()
        from django.core.management import call_command
        print("  [Staticfiles] Syncing static assets to staticfiles/...")
        call_command("collectstatic", interactive=False, verbosity=0)
        print("  [Staticfiles] Assets synced successfully.")
    except Exception as e:
        print(f"  [Staticfiles] Notice: {e}")

    try:
        from waitress import serve
        from config.wsgi import application
        serve(application, host="127.0.0.1", port=8000, threads=4)
    except ImportError as e:
        print(f"Error starting Waitress: {e}")
        print("Please ensure waitress is installed: pip install waitress")
        sys.exit(1)

if __name__ == "__main__":
    run_prod()
