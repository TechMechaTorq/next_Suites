import os, time, requests
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

API = os.environ.get("NA_API", "http://127.0.0.1:8000")
console = Console()

def get_active():
    try:
        r = requests.get(f"{API}/.well-known/nextattendance", timeout=5)
        r.raise_for_status()
        return r.json()
    except Exception:
        return {"active": False}

def get_attendees(session_id):
    try:
        r = requests.get(f"{API}/sessions/{session_id}/attendees", timeout=5)
        r.raise_for_status()
        return r.json()
    except Exception:
        return None

def render_idle():
    console.clear()
    console.rule("[bold cyan]nextAttendance • Waiting for session[/]")
    console.print("\nNo active session.\n", style="yellow")
    console.print("This screen refreshes every 2s.", style="dim")

def render_session(data):
    console.clear()
    head = f"[bold white]{data.get('dept','DEPT')}[/] • [bold white]{data.get('subjectName','SUBJECT')}[/]"
    ssid = data.get("ssid","SSID")
    pin  = data.get("pin","0000")

    console.rule("[bold cyan]nextAttendance • Session Active[/]")
    console.print(Panel.fit(f"SSID: [bold green]{ssid}[/]\nPIN: [bold magenta]{pin}[/]", title=head))

    rows = data.get("attendees", [])
    table = Table(show_lines=False, header_style="bold")
    table.add_column("Roll No"); table.add_column("Name"); table.add_column("Face"); table.add_column("Time (UTC)")

    for a in sorted(rows, key=lambda x: x.get("rollNo","")):
        face = "✓" if a.get("faceDetected") else "✗"
        table.add_row(a.get("rollNo",""), a.get("name",""), face, str(a.get("at","")))

    console.print(table)
    console.print("\n[dim]Refreshes every 2s • Session auto-ends after 5 min[/]")

def main():
    last_session = None
    while True:
        try:
            active = get_active()
            if not active.get("active"):
                render_idle()
            else:
                sid = active.get("sessionId")
                if sid != last_session:
                    last_session = sid
                details = get_attendees(sid)
                render_session(details) if details else render_idle()
        except KeyboardInterrupt:
            break
        except Exception as e:
            console.print(f"[red]Error:[/] {e}")
        time.sleep(2)

if __name__ == "__main__":
    main()
