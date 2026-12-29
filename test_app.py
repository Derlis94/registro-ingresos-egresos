import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app


class Movimientos(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        ruta = patch.object(app, "DB_PATH", Path(carpeta.name) / "test.db")
        ruta.start()
        self.addCleanup(ruta.stop)
        app.crear_base_de_datos()
        self.c = app.app.test_client()
        html = self.ver("/nuevo")
        self.datos = dict(fecha="2024-02-29", tipo="Ingreso", concepto="Prueba A",
                          monto="5000", csrf_token=re.search('name="csrf_token" value="([^"]+)"', html)[1])

    def ver(self, ruta="/"):
        r = self.c.get(ruta)
        self.assertEqual(r.status_code, 200)
        return r.get_data(as_text=True)

    def enviar(self, ruta="/nuevo", **cambios):
        r = self.c.post(ruta, data=self.datos | cambios)
        self.assertEqual(r.status_code, 302)

    def test_ciclo_y_persistencia(self):
        self.enviar()
        app.crear_base_de_datos()
        self.assertIn("Prueba A", self.ver())
        self.assertIn(self.datos["csrf_token"], self.ver("/editar/1"))
        self.enviar("/editar/1", concepto="Cambio")
        self.assertIn("Cambio", self.ver())
        self.assertNotIn("Prueba A", self.ver())
        self.enviar("/eliminar/1")
        self.assertNotIn("Cambio", self.ver())
        self.assertEqual(self.c.get("/editar/1").status_code, 404)

    def test_filtros_y_resumen(self):
        self.enviar()
        self.enviar(tipo="Egreso", concepto="Prueba B", monto="1200", fecha="2024-03-01")
        html = self.ver()
        for importe in ("5.000", "1.200", "3.800"):
            self.assertIn(f"<strong>{importe} Gs.</strong>", html)
        for filtro in ("buscar=Prueba+B", "tipo=Egreso", "mes=2024-03&fecha_hasta=2024-02-29",
                       "fecha_desde=2024-03-01&fecha_hasta=2024-03-01"):
            html = self.ver("/?" + filtro)
            self.assertIn("Prueba B", html)
            self.assertNotIn("Prueba A", html)
            self.assertIn("-1.200 Gs.", html)
        self.assertIn("posterior", self.ver("/?fecha_desde=2024-04-01&fecha_hasta=2024-01-01"))

    def test_invalidos(self):
        for campo, valores in dict(monto=["0", "-1", "1.2", "abc", str(2**63)],
                                   fecha=["2023-02-29", "20240101", ""],
                                   tipo=["Otro"], concepto=[" ", "a"*101]).items():
            for valor in valores:
                r = self.c.post("/nuevo", data=self.datos | {campo: valor})
                self.assertEqual(r.status_code, 200)
        self.assertNotIn("/editar/", self.ver())

    def test_seguridad(self):
        self.enviar(concepto="<b>Dato</b>")
        self.assertIn("&lt;b&gt;Dato", self.ver())
        self.assertIn(self.datos["csrf_token"], self.ver())
        self.assertEqual(self.c.get("/eliminar/1").status_code, 405)
        for ruta in ("/nuevo", "/editar/1", "/eliminar/1"):
            self.assertEqual(self.c.post(ruta).status_code, 400)

    def test_suma_grande(self):
        self.enviar(monto=str(2**63 - 1))
        self.enviar(monto="1")
        self.assertIn("9.223.372.036.854.775.808 Gs.", self.ver())
