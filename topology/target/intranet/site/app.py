from pathlib import Path
from functools import wraps
import sqlite3
from textwrap import indent
from flask import Flask, g, render_template, request, redirect, url_for, flash, abort, session
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
INSTANCE_DIR.mkdir(exist_ok=True)
DATABASE = INSTANCE_DIR / "archivesure.db"

app = Flask(__name__)
app.secret_key = "change-this-secret-for-your-lab"


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            organization TEXT NOT NULL,
            contact_name TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            contract_number TEXT NOT NULL UNIQUE
        );

        CREATE TABLE IF NOT EXISTS rentals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER NOT NULL,
            city TEXT NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS containers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rental_id INTEGER NOT NULL,
            container_number TEXT NOT NULL,
            carton_count INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (rental_id) REFERENCES rentals(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            last_name TEXT NOT NULL,
            first_name TEXT NOT NULL,
            role TEXT NOT NULL,
            arrival_date TEXT NOT NULL,
            departure_date TEXT
        );
    """)
    # Création d'un compte par défaut s'il n'y a aucun utilisateur
    user_exists = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if user_exists == 0:
        db.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            ("admin", generate_password_hash("admin123"))
        )
    db.commit()
    db.close()


def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if "user_id" not in session:
            flash("Veuillez vous connecter pour accéder à cette page.", "error")
            return redirect(url_for("login"))
        return view(**kwargs)
    return wrapped_view


def required(name):
    return request.form.get(name, "").strip()


def parse_containers(raw):
    """One container per line: container-number;number-of-cartons."""
    result = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = [part.strip() for part in line.split(";")]
        if len(parts) != 2 or not parts[0]:
            raise ValueError("Chaque ligne de conteneur doit respecter : numéro;nombre de cartons.")
        try:
            count = int(parts[1])
            if count < 0:
                raise ValueError
        except ValueError:
            raise ValueError("Le nombre de cartons doit être un entier positif ou nul.")
        result.append((parts[0], count))
    return result


# --- AUTHENTIFICATION ---
@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("home"))
        
    if request.method == "POST":
        username = required("username")
        password = request.form.get("password", "")
        
        user = get_db().execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Identifiant ou mot de passe incorrect.", "error")
        else:
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            flash(f"Bienvenue, {user['username']}.", "success")
            return redirect(url_for("home"))
            
    return render_template("login.html")


@app.post("/logout")
def logout():
    session.clear()
    flash("Vous avez été déconnecté.", "success")
    return redirect(url_for("login"))


# --- ROUTES PRINCIPALES ---

@app.route("/")
@login_required
def home():
    db = get_db()
    counts = {
        "clients": db.execute("SELECT COUNT(*) FROM clients").fetchone()[0],
        "rentals": db.execute("SELECT COUNT(*) FROM rentals").fetchone()[0],
        "employees": db.execute("SELECT COUNT(*) FROM employees").fetchone()[0],
    }
    return render_template("home.html", counts=counts)


@app.route("/clients")
@login_required
def clients():
    rows = get_db().execute("""
        SELECT c.*, COUNT(r.id) AS rental_count
        FROM clients c LEFT JOIN rentals r ON r.client_id = c.id
        GROUP BY c.id ORDER BY c.organization
    """).fetchall()
    return render_template("clients.html", clients=rows)


@app.route("/clients/new", methods=["GET", "POST"])
@login_required
def client_new():
    if request.method == "POST":
        values = (required("organization"), required("contact_name"),
                  required("email"), required("phone"), required("contract_number"))
        if not values[0] or not values[1] or not values[4]:
            flash("Organisation, contact et numéro de contrat sont obligatoires.", "error")
        else:
            try:
                db = get_db()
                db.execute("""INSERT INTO clients
                    (organization, contact_name, email, phone, contract_number)
                    VALUES (?, ?, ?, ?, ?)""", values)
                db.commit()
                flash("Client ajouté.", "success")
                return redirect(url_for("clients"))
            except sqlite3.IntegrityError:
                flash("Ce numéro de contrat existe déjà.", "error")
    return render_template("client_form.html", client=None)


@app.route("/clients/<int:client_id>/edit", methods=["GET", "POST"])
@login_required
def client_edit(client_id):
    db = get_db()
    client = db.execute("SELECT * FROM clients WHERE id=?", (client_id,)).fetchone()
    if client is None:
        abort(404)
    if request.method == "POST":
        values = (required("organization"), required("contact_name"),
                  required("email"), required("phone"), required("contract_number"), client_id)
        if not values[0] or not values[1] or not values[4]:
            flash("Organisation, contact et numéro de contrat sont obligatoires.", "error")
        else:
            try:
                db.execute("""UPDATE clients SET organization=?, contact_name=?, email=?,
                    phone=?, contract_number=? WHERE id=?""", values)
                db.commit()
                flash("Client modifié.", "success")
                return redirect(url_for("clients"))
            except sqlite3.IntegrityError:
                flash("Ce numéro de contrat est déjà utilisé.", "error")
    return render_template("client_form.html", client=client)


@app.post("/clients/<int:client_id>/delete")
@login_required
def client_delete(client_id):
    db = get_db()
    db.execute("DELETE FROM clients WHERE id=?", (client_id,))
    db.commit()
    flash("Client et locations associées supprimés.", "success")
    return redirect(url_for("clients"))


@app.route("/clients/<int:client_id>/rentals/new", methods=["GET", "POST"])
@login_required
def rental_new(client_id):
    db = get_db()
    client = db.execute("SELECT * FROM clients WHERE id=?", (client_id,)).fetchone()
    if client is None:
        abort(404)
    if request.method == "POST":
        try:
            containers = parse_containers(request.form.get("containers", ""))
            city, start, end = required("city"), required("start_date"), required("end_date")
            if not city or not start or not end:
                raise ValueError("Ville et dates de début et de fin obligatoires.")
            if end < start:
                raise ValueError("La date de fin doit être postérieure ou égale à la date de début.")
            cur = db.execute("INSERT INTO rentals (client_id, city, start_date, end_date) VALUES (?, ?, ?, ?)",
                             (client_id, city, start, end))
            rental_id = cur.lastrowid
            db.executemany("INSERT INTO containers (rental_id, container_number, carton_count) VALUES (?, ?, ?)",
                           [(rental_id, number, count) for number, count in containers])
            db.commit()
            flash("Location ajoutée.", "success")
            return redirect(url_for("clients"))
        except ValueError as exc:
            flash(str(exc), "error")
    return render_template("rental_form.html", client=client, rental=None, container_text="")


@app.route("/rentals/<int:rental_id>/edit", methods=["GET", "POST"])
@login_required
def rental_edit(rental_id):
    db = get_db()
    rental = db.execute("""SELECT r.*, c.organization, c.id AS client_id
                           FROM rentals r JOIN clients c ON c.id=r.client_id
                           WHERE r.id=?""", (rental_id,)).fetchone()
    if rental is None:
        abort(404)
    existing = db.execute("SELECT * FROM containers WHERE rental_id=? ORDER BY id", (rental_id,)).fetchall()
    container_text = "\n".join(f"{c['container_number']};{c['carton_count']}" for c in existing)
    if request.method == "POST":
        try:
            containers = parse_containers(request.form.get("containers", ""))
            city, start, end = required("city"), required("start_date"), required("end_date")
            if not city or not start or not end:
                raise ValueError("Ville et dates de début et de fin obligatoires.")
            if end < start:
                raise ValueError("La date de fin doit être postérieure ou égale à la date de début.")
            db.execute("UPDATE rentals SET city=?, start_date=?, end_date=? WHERE id=?",
                       (city, start, end, rental_id))
            db.execute("DELETE FROM containers WHERE rental_id=?", (rental_id,))
            db.executemany("INSERT INTO containers (rental_id, container_number, carton_count) VALUES (?, ?, ?)",
                           [(rental_id, number, count) for number, count in containers])
            db.commit()
            flash("Location modifiée.", "success")
            return redirect(url_for("clients"))
        except ValueError as exc:
            flash(str(exc), "error")
        container_text = request.form.get("containers", "")
    return render_template("rental_form.html", client=rental, rental=rental, container_text=container_text)



@app.post("/rentals/int:rental_id/delete")
@login_required
def rental_delete(rental_id):
    db = get_db()
    db.execute("DELETE FROM rentals WHERE id=?", (rental_id,))
    db.commit()
    flash("Location supprimée.", "success")
    return redirect(url_for("clients"))


@app.route("/rh")
def employees():
    rows = get_db().execute("SELECT * FROM employees ORDER BY last_name, first_name").fetchall()
    return render_template("employees.html", employees=rows)


@app.route("/rh/new", methods=["GET", "POST"])
def employee_new():
    if request.method == "POST":
        values = (required("last_name"), required("first_name"), required("role"),
                  required("arrival_date"), required("departure_date") or None)
        if not all(values[:4]):
            flash("Nom, prénom, rôle et date d'arrivée sont obligatoires.", "error")
        elif values[4] and values[4] < values[3]:
            flash("La date de départ ne peut pas précéder la date d'arrivée.", "error")
        else:
            get_db().execute("""INSERT INTO employees
                (last_name, first_name, role, arrival_date, departure_date)
                VALUES (?, ?, ?, ?, ?)""", values)
            get_db().commit()
            flash("Employé ajouté.", "success")
            return redirect(url_for("employees"))
    return render_template("employee_form.html", employee=None)


@app.route("/rh/<int:employee_id>/edit", methods=["GET", "POST"])
def employee_edit(employee_id):
    db = get_db()
    employee = db.execute("SELECT * FROM employees WHERE id=?", (employee_id,)).fetchone()
    if employee is None:
        abort(404)
    if request.method == "POST":
        values = (required("last_name"), required("first_name"), required("role"),
                  required("arrival_date"), required("departure_date") or None, employee_id)
        if not all(values[:4]):
            flash("Nom, prénom, rôle et date d'arrivée sont obligatoires.", "error")
        elif values[4] and values[4] < values[3]:
            flash("La date de départ ne peut pas précéder la date d'arrivée.", "error")
        else:
            db.execute("""UPDATE employees SET last_name=?, first_name=?, role=?,
                arrival_date=?, departure_date=? WHERE id=?""", values)
            db.commit()
            flash("Employé modifié.", "success")
            return redirect(url_for("employees"))
    return render_template("employee_form.html", employee=employee)


@app.post("/rh/<int:employee_id>/delete")
def employee_delete(employee_id):
    db = get_db()
    db.execute("DELETE FROM employees WHERE id=?", (employee_id,))
    db.commit()
    flash("Employé supprimé.", "success")
    return redirect(url_for("employees"))



@app.context_processor
def template_helpers():
    def get_rentals(client_id):
        return get_db().execute(
            "SELECT * FROM rentals WHERE client_id=? ORDER BY start_date DESC", (client_id,)
        ).fetchall()

    def get_containers(rental_id):
        return get_db().execute(
            "SELECT * FROM containers WHERE rental_id=? ORDER BY container_number", (rental_id,)
        ).fetchall()

    return {"get_rentals": get_rentals, "get_containers": get_containers}


init_db()

if __name__ == "__main__":
    # Accessible depuis les autres machines du réseau du TP.
    app.run(host="0.0.0.0", port=80, debug=True)
