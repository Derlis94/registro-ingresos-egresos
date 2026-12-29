import secrets
from contextlib import closing
from flask import session, abort
from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
from pathlib import Path
from datetime import date

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


@app.template_global()
def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


@app.before_request
def proteger_formularios():
    if request.method == "POST":
        token = request.form.get("csrf_token", "")
        if not token.isascii() or not secrets.compare_digest(token, csrf_token()):
            abort(400, "Formulario vencido o inválido. Recargue la página.")


def validar_fecha(valor):
    if date.fromisoformat(valor).isoformat() != valor:
        raise ValueError("Se requiere AAAA-MM-DD")


def resumen(filas):
    totales = {"Ingreso": 0, "Egreso": 0}
    for fila in filas:
        totales[fila["tipo"]] += fila["monto"]
    return totales["Ingreso"], totales["Egreso"]


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "finanzas.db"

MESES_ES = (
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
)


def conectar_db():
    conexion = sqlite3.connect(DB_PATH)
    conexion.row_factory = sqlite3.Row
    return conexion


def crear_base_de_datos():
    with closing(conectar_db()) as conexion, conexion:
        conexion.execute("""
            CREATE TABLE IF NOT EXISTS movimientos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                tipo TEXT NOT NULL CHECK(tipo IN ('Ingreso', 'Egreso')),
                concepto TEXT NOT NULL,
                monto INTEGER NOT NULL CHECK(monto > 0)
            )
        """)


def validar_movimiento(fecha, tipo, concepto, monto):
    errores = []

    if not fecha:
        errores.append("La fecha es obligatoria.")
    else:
        try:
            validar_fecha(fecha)
        except ValueError:
            errores.append("La fecha ingresada no es válida.")

    if tipo not in ("Ingreso", "Egreso"):
        errores.append("El tipo debe ser Ingreso o Egreso.")

    concepto = concepto.strip()

    if not concepto:
        errores.append("El concepto es obligatorio.")
    elif len(concepto) > 100:
        errores.append("El concepto no puede superar los 100 caracteres.")

    try:
        if not monto.isascii() or not monto.isdecimal() or len(monto) > 19:
            raise ValueError
        monto = int(monto)
        if monto > 2**63 - 1:
            errores.append("El monto supera el máximo admitido por SQLite.")
        if monto <= 0:
            errores.append("El monto debe ser mayor que 0.")
    except (ValueError, TypeError):
        errores.append("El monto debe ser un número entero válido.")
        monto = 0

    return errores, concepto, monto


def obtener_mes_anterior(hoy):
    if hoy.month == 1:
        return f"{hoy.year - 1}-12"
    return f"{hoy.year}-{hoy.month - 1:02d}"


def nombre_mes(valor):
    """Convierte '2026-08' en 'Agosto 2026'."""
    try:
        anio, mes = valor.split("-")
        numero_mes = int(mes)
        if numero_mes < 1 or numero_mes > 12:
            return valor
        return f"{MESES_ES[numero_mes - 1]} {anio}"
    except (ValueError, AttributeError):
        return valor


@app.template_filter("guaranies")
def formato_guaranies(valor):
    try:
        return f"{int(valor):,}".replace(",", ".") + " Gs."
    except (TypeError, ValueError):
        return "0 Gs."


@app.template_filter("fecha_py")
def formato_fecha(valor):
    try:
        return date.fromisoformat(valor).strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return valor


@app.route("/")
def inicio():
    buscar = request.args.get("buscar", "").strip()
    tipo_filtro = request.args.get("tipo", "")
    mes_filtro = request.args.get("mes", "").strip()
    fecha_desde = request.args.get("fecha_desde", "")
    fecha_hasta = request.args.get("fecha_hasta", "")

    hoy = date.today()
    mes_actual = hoy.strftime("%Y-%m")
    mes_anterior = obtener_mes_anterior(hoy)

    if tipo_filtro not in ("", "Ingreso", "Egreso"):
        flash("El tipo de movimiento seleccionado no es válido.", "error")
        tipo_filtro = ""

    for nombre, valor in (("Fecha desde", fecha_desde), ("Fecha hasta", fecha_hasta)):
        if valor:
            try:
                validar_fecha(valor)
            except ValueError:
                flash(f"{nombre} no es una fecha válida.", "error")
                if nombre == "Fecha desde":
                    fecha_desde = ""
                else:
                    fecha_hasta = ""

    # Validar mes manual si existe.
    if mes_filtro:
        try:
            validar_fecha(f"{mes_filtro}-01")
        except ValueError:
            flash("El mes seleccionado no es válido.", "error")
            mes_filtro = ""

    # El filtro por mes tiene prioridad sobre Desde/Hasta.
    if not mes_filtro and fecha_desde and fecha_hasta and fecha_desde > fecha_hasta:
        flash(
            "La fecha desde no puede ser posterior a la fecha hasta.",
            "error"
        )
        fecha_desde = ""
        fecha_hasta = ""

    condiciones = " WHERE 1=1"
    parametros = []

    if tipo_filtro in ("Ingreso", "Egreso"):
        condiciones += " AND tipo = ?"
        parametros.append(tipo_filtro)

    if buscar:
        condiciones += " AND concepto LIKE ?"
        parametros.append(f"%{buscar}%")

    if mes_filtro:
        condiciones += " AND substr(fecha, 1, 7) = ?"
        parametros.append(mes_filtro)
    else:
        if fecha_desde:
            condiciones += " AND fecha >= ?"
            parametros.append(fecha_desde)

        if fecha_hasta:
            condiciones += " AND fecha <= ?"
            parametros.append(fecha_hasta)

    consulta_movimientos = (
        "SELECT * FROM movimientos"
        + condiciones
        + " ORDER BY fecha DESC, id DESC"
    )

    with closing(conectar_db()) as conexion:
        movimientos = conexion.execute(consulta_movimientos, parametros).fetchall()
        # Los enteros de Python permiten sumar importes que juntos exceden 64 bits.
        ingresos, egresos = resumen(conexion.execute("SELECT tipo, monto FROM movimientos"))

    saldo = ingresos - egresos
    ingresos_filtrados, egresos_filtrados = resumen(movimientos)
    balance_filtrado = ingresos_filtrados - egresos_filtrados

    filtros_activos = bool(
        buscar or tipo_filtro or mes_filtro or fecha_desde or fecha_hasta
    )

    if mes_filtro:
        periodo_titulo = nombre_mes(mes_filtro)
    elif fecha_desde and fecha_hasta:
        periodo_titulo = f"{formato_fecha(fecha_desde)} al {formato_fecha(fecha_hasta)}"
    elif fecha_desde:
        periodo_titulo = f"Desde {formato_fecha(fecha_desde)}"
    elif fecha_hasta:
        periodo_titulo = f"Hasta {formato_fecha(fecha_hasta)}"
    else:
        periodo_titulo = "Todos los movimientos"

    return render_template(
        "index.html",
        movimientos=movimientos,
        ingresos=ingresos,
        egresos=egresos,
        saldo=saldo,
        ingresos_filtrados=ingresos_filtrados,
        egresos_filtrados=egresos_filtrados,
        balance_filtrado=balance_filtrado,
        filtros_activos=filtros_activos,
        periodo_titulo=periodo_titulo,
        buscar=buscar,
        tipo_filtro=tipo_filtro,
        mes_filtro=mes_filtro,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        mes_actual=mes_actual,
        mes_anterior=mes_anterior
    )


@app.route("/nuevo", methods=["GET", "POST"])
def nuevo():
    if request.method == "POST":
        fecha = request.form.get("fecha", "")
        tipo = request.form.get("tipo", "")
        concepto = request.form.get("concepto", "")
        monto = request.form.get("monto", "")

        errores, concepto_limpio, monto_convertido = validar_movimiento(
            fecha,
            tipo,
            concepto,
            monto
        )

        if errores:
            for error in errores:
                flash(error, "error")

            formulario = {
                "fecha": fecha,
                "tipo": tipo,
                "concepto": concepto,
                "monto": monto
            }

            return render_template(
                "nuevo.html",
                formulario=formulario
            )

        with closing(conectar_db()) as conexion, conexion:
            conexion.execute(
                """
                INSERT INTO movimientos (fecha, tipo, concepto, monto)
                VALUES (?, ?, ?, ?)
                """,
                (fecha, tipo, concepto_limpio, monto_convertido)
            )

        flash("Movimiento registrado correctamente.", "success")
        return redirect(url_for("inicio"))

    return render_template("nuevo.html", formulario={})


@app.route("/editar/<int:movimiento_id>", methods=["GET", "POST"])
def editar(movimiento_id):
    if movimiento_id > 2**63 - 1:
        abort(404)
    with closing(conectar_db()) as conexion, conexion:
        movimiento = conexion.execute(
            "SELECT * FROM movimientos WHERE id = ?",
            (movimiento_id,)
        ).fetchone()

        if movimiento is None:
            return "Movimiento no encontrado", 404

        if request.method == "POST":
            fecha = request.form.get("fecha", "")
            tipo = request.form.get("tipo", "")
            concepto = request.form.get("concepto", "")
            monto = request.form.get("monto", "")

            errores, concepto_limpio, monto_convertido = validar_movimiento(
                fecha,
                tipo,
                concepto,
                monto
            )

            formulario = {
                "fecha": fecha,
                "tipo": tipo,
                "concepto": concepto,
                "monto": monto
            }

            if errores:
                for error in errores:
                    flash(error, "error")

                return render_template(
                    "editar.html",
                    movimiento=movimiento,
                    formulario=formulario
                )

            conexion.execute(
                """
                UPDATE movimientos
                SET fecha = ?, tipo = ?, concepto = ?, monto = ?
                WHERE id = ?
                """,
                (fecha, tipo, concepto_limpio, monto_convertido, movimiento_id)
            )

            flash("Movimiento actualizado correctamente.", "success")
            return redirect(url_for("inicio"))

        formulario = {
            "fecha": movimiento["fecha"],
            "tipo": movimiento["tipo"],
            "concepto": movimiento["concepto"],
            "monto": movimiento["monto"]
        }

    return render_template(
        "editar.html",
        movimiento=movimiento,
        formulario=formulario
    )


@app.route("/eliminar/<int:movimiento_id>", methods=["POST"])
def eliminar(movimiento_id):
    if movimiento_id > 2**63 - 1:
        abort(404)
    with closing(conectar_db()) as conexion, conexion:
        resultado = conexion.execute(
            "DELETE FROM movimientos WHERE id = ?",
            (movimiento_id,)
        )

    if resultado.rowcount > 0:
        flash("Movimiento eliminado correctamente.", "success")
    else:
        flash(
            "No se encontró el movimiento que intentaste eliminar.",
            "error"
        )

    return redirect(url_for("inicio"))


if __name__ == "__main__":
    crear_base_de_datos()
    app.run(debug=False)
