import json
import os
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler

import db

HOST = "localhost"
PORT = 7153
STATIC_DIR = os.path.dirname(os.path.abspath(__file__))

VALID_AGE_GROUPS = {"儿童", "青少年", "成人"}
VALID_TECHNIQUES = {"浮雕", "镂空", "立体", "综合"}
VALID_EVALUATIONS = {"优秀", "良好", "一般", "需改进"}
VALID_COMPETITIONS = {"未参赛", "获奖", "未获奖"}


class ValidationError(Exception):
    pass


def validate_enum(value, allowed, field_name):
    if value not in allowed:
        raise ValidationError(f"{field_name}必须是以下值之一：{', '.join(sorted(allowed))}")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, content_type="application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.wfile.write(body)

    def _json(self, data, code=200):
        self._send(code, json.dumps(data, ensure_ascii=False))

    def _read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length:
            return json.loads(self.rfile.read(length))
        return {}

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,DELETE,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        params = urllib.parse.parse_qs(parsed.query)

        if path == "/" or path == "/index.html":
            self._serve_static("index.html", "text/html; charset=utf-8")
            return

        routes = {
            "/api/students": lambda: db.get_students(),
            "/api/courses": lambda: db.get_courses(),
            "/api/artworks": lambda: db.get_artworks(),
            "/api/stats/top5": lambda: db.top5_this_month(),
            "/api/stats/avg-hours": lambda: self._avg_hours(params),
        }

        if path in routes:
            try:
                self._json(routes[path]())
            except Exception as e:
                self._json({"error": str(e)}, 500)
            return

        if path.startswith("/api/students/") or path.startswith("/api/courses/") or path.startswith("/api/artworks/"):
            parts = path.rstrip("/").split("/")
            if len(parts) == 4:
                try:
                    rid = int(parts[3])
                    table_map = {"students": "students", "courses": "courses", "artworks": "artworks"}
                    table = table_map.get(parts[2])
                    if table:
                        row = db.query(f"SELECT * FROM {table} WHERE id = ?", (rid,), one=True)
                        if row:
                            self._json(row)
                            return
                except ValueError:
                    pass
            self._json({"error": "not found"}, 404)
            return

        self._json({"error": "not found"}, 404)

    def _avg_hours(self, params):
        tech = params.get("technique", ["综合"])[0]
        validate_enum(tech, VALID_TECHNIQUES, "技法方向")
        avg = db.avg_hours_by_technique(tech)
        if avg is None:
            return {"technique": tech, "avg_hours": None, "message": "暂无学员数据"}
        return {"technique": tech, "avg_hours": avg}

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        try:
            body = self._read_body()
        except Exception:
            self._json({"error": "invalid json"}, 400)
            return

        try:
            if path == "/api/students":
                validate_enum(body["age_group"], VALID_AGE_GROUPS, "年龄段")
                validate_enum(body["technique"], VALID_TECHNIQUES, "技法方向")
                sid = db.add_student(body["nickname"], body["age_group"], body["technique"])
                self._json({"id": sid}, 201)
            elif path == "/api/courses":
                duration = body["duration_hours"]
                if not isinstance(duration, (int, float)) or duration <= 0:
                    raise ValidationError("课程时长必须为正数")
                validate_enum(body["evaluation"], VALID_EVALUATIONS, "教师评价")
                sid = db.add_course(
                    body["student_id"], body["course_date"],
                    body["topic"], duration, body["evaluation"],
                )
                self._json({"id": sid}, 201)
            elif path == "/api/artworks":
                validate_enum(body["technique"], VALID_TECHNIQUES, "使用技法")
                validate_enum(body.get("competition", "未参赛"), VALID_COMPETITIONS, "参赛情况")
                sid = db.add_artwork(
                    body["student_id"], body["title"],
                    body["completed_date"], body["technique"], body.get("competition", "未参赛"),
                )
                self._json({"id": sid}, 201)
            else:
                self._json({"error": "not found"}, 404)
        except ValidationError as e:
            self._json({"error": str(e)}, 400)
        except Exception as e:
            self._json({"error": str(e)}, 400)

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        parts = path.rstrip("/").split("/")

        if len(parts) == 4:
            table_map = {"students": db.delete_student, "courses": db.delete_course, "artworks": db.delete_artwork}
            fn = table_map.get(parts[2])
            if fn:
                try:
                    fn(int(parts[3]))
                    self._json({"ok": True})
                    return
                except Exception as e:
                    self._json({"error": str(e)}, 400)
                    return

        self._json({"error": "not found"}, 404)

    def _serve_static(self, filename, content_type):
        filepath = os.path.join(STATIC_DIR, filename)
        if os.path.isfile(filepath):
            with open(filepath, "rb") as f:
                self._send(200, f.read(), content_type)
        else:
            self._send(404, b"not found", "text/plain")


def main():
    db.init_db()
    server = HTTPServer((HOST, PORT), Handler)
    print(f"纸雕艺术工作坊管理工具已启动 → http://{HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止")
        server.server_close()


if __name__ == "__main__":
    main()
