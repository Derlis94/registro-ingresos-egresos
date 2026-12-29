# Mi Caja | Registro de ingresos y egresos

Aplicación local para registrar movimientos en guaraníes y consultar el saldo general o el balance de un período. Desarrollada por [Derlis Escobar](https://github.com/Derlis94) · [Portafolio](https://derlis94.github.io/).

## Instalación

Se necesitan Git y Python 3 con pip, venv y sqlite3. La instalación limpia se probó en Windows con Python 3.15.3 y Flask 3.1.3. Las instrucciones de Linux presuponen que el sistema incluye esos módulos.

Una vez publicado el repositorio, clonalo con estos comandos.

~~~sh
git clone https://github.com/Derlis94/registro-ingresos-egresos.git
cd registro-ingresos-egresos
~~~

Si ya tenés una copia local, abrí la terminal en la carpeta que contiene app.py.

### Windows (PowerShell)

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
~~~

### Linux

~~~bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
~~~

## Primer uso

Al ejecutar **app.py** se crea automáticamente **finanzas.db** junto al archivo si todavía no existe. La carpeta debe permitir escritura. La tabla movimientos empieza vacía y se conserva en los siguientes arranques. No hace falta importar datos ni ejecutar scripts SQL.

Abrí [Mi Caja](http://127.0.0.1:5000/) y seleccioná **Nuevo movimiento**. Elegí la fecha y el tipo (Ingreso o Egreso), escribí un concepto de hasta 100 caracteres y un importe entero positivo sin separadores. Cada movimiento recibe un identificador automático.

- El listado muestra primero las fechas más recientes. Desde cada fila podés editar o eliminar con confirmación.
- Buscá por concepto y filtrá por tipo, mes o intervalo inclusivo. El mes tiene prioridad sobre el intervalo. También hay accesos al mes actual y al anterior.
- El saldo general incluye todos los registros. Al filtrar, el resumen adicional calcula ingresos menos egresos solo para los resultados visibles.

Detené el servidor con Ctrl+C. Para volver a iniciarlo, repetí el último comando de tu sistema.

## Organización

| Archivo o carpeta | Contenido |
| --- | --- |
| app.py | Rutas Flask, validaciones, consultas SQLite y cálculos |
| templates/ | Vistas Jinja de inicio, alta y edición |
| static/style.css | Estilos de la interfaz |
| requirements.txt | Dependencia directa de Python |
| test_app.py | Pruebas de integración con bases temporales |
| .gitignore | Exclusiones para Git, incluida la base local |

## Pruebas

Desde la raíz, ejecutá el comando correspondiente. Cada prueba crea una base temporal independiente con datos ficticios.

~~~powershell
.\.venv\Scripts\python.exe -m unittest -v
~~~

~~~bash
.venv/bin/python -m unittest -v
~~~

## Uso local y privacidad

La aplicación está pensada para una sola persona en su equipo. Carece de autenticación y la base SQLite se guarda sin cifrado. No expongas el servidor de desarrollo a la red ni compartas la base, sus copias o capturas con datos reales. La clave de sesión se genera al iniciar el proceso. Si reiniciás el servidor, recargá los formularios abiertos antes de enviarlos.
