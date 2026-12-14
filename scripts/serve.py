"""Start both local services in the current terminal."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

root = Path(__file__).resolve().parents[1]
commands = [
    ([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
     root / "apps/api"),
    (["node", "node_modules/next/dist/bin/next", "dev", "--hostname", "127.0.0.1", "--port", "3000"],
     root / "apps/web"),
]


def responding(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=.25):
            return True
    except OSError:
        return False


def main():
    if responding(8000) and responding(3000):
        print("Ports 3000 and 8000 are already in use. Existing Adwise URL: http://127.0.0.1:3000")
        return 0
    if responding(8000) or responding(3000):
        sys.exit("Port 3000 or 8000 is already in use.")
    os.environ.setdefault("NEXT_TELEMETRY_DISABLED","1")
    services = []
    try:
        for command, cwd in commands:
            child_env=os.environ.copy()
            if cwd.name=="web":
                child_env={key:value for key,value in child_env.items()
                           if key!="OPENAI_API_KEY" and not key.startswith("ADWISE_OPENAI_")}
            services.append(subprocess.Popen(command,cwd=cwd,env=child_env))
        print("Adwise AI will be available at http://127.0.0.1:3000", flush=True)
        while all(service.poll() is None for service in services):
            time.sleep(.4)
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        for service in services:
            if service.poll() is None:
                service.terminate()
        for service in services:
            service.wait()


if __name__ == "__main__":
    sys.exit(main())
