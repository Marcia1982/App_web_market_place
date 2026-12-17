import importlib.util, shutil, tempfile
from pathlib import Path
import duckdb

spec = importlib.util.spec_from_file_location("val", "pipeline/03_validar.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

tmpdir = Path(tempfile.gettempdir()) / "olist_prueba_fallos"
shutil.rmtree(tmpdir, ignore_errors=True)
tmpdir.mkdir(parents=True)
tmpdb = tmpdir / "olist.duckdb"
shutil.copy("olist.duckdb", tmpdb)

con = duckdb.connect(str(tmpdb))
# rompe reglas 2 y 3 (faltan items)
con.execute("DELETE FROM limpio.items_pedido WHERE id_pedido IN (SELECT id_pedido FROM limpio.items_pedido ORDER BY id_pedido LIMIT 3)")
# rompe regla 4 y 5 (pagos duplicados)
con.execute("INSERT INTO limpio.pagos SELECT * FROM limpio.pagos ORDER BY id_pedido LIMIT 2")
# rompe regla 6
con.execute("UPDATE limpio.resenas SET calificacion = 7 WHERE id_pedido IN (SELECT id_pedido FROM limpio.resenas ORDER BY id_pedido LIMIT 2)")
con.execute("UPDATE limpio.items_pedido SET precio = -1 WHERE id_pedido IN (SELECT id_pedido FROM limpio.items_pedido ORDER BY id_pedido LIMIT 1)")
# rompe regla 7
con.execute("UPDATE limpio.pedidos SET fecha_entrega = fecha_compra - INTERVAL 1 DAY WHERE id_pedido IN (SELECT id_pedido FROM limpio.pedidos WHERE fecha_entrega IS NOT NULL ORDER BY id_pedido LIMIT 2)")
# rompe regla 8 y tambien 2 y 3
con.execute("INSERT INTO limpio.items_pedido VALUES ('PEDIDO_INEXISTENTE', 1, 'PRODUCTO_INEXISTENTE', 'VENDEDOR_INEXISTENTE', NULL, 10.00, 1.00)")
con.close()

m.BASE = tmpdb
m.INFORME = tmpdir / "reporte_validacion.md"
code = m.main()
print("CODIGO DE SALIDA DE PRUEBA:", code)
texto = m.INFORME.read_text(encoding="utf-8")
print("FALLIDA aparece:", texto.count("FALLIDA"))
print("Ejemplos de filas que incumplen:", texto.count("Filas que incumplen la regla"))
