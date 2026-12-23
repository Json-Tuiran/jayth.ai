# Todas las pruebas, como «python -m unittest discover -s tests», y en GitHub deja a la vista qué falló y por qué: el registro
# de una compilación solo se puede leer con sesión iniciada, y así basta con abrir la página de la ejecución.
import os, sys, unittest


def _aviso(nivel, titulo, texto):
    limpio = lambda t: t.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
    print("::%s title=%s::%s" % (nivel, limpio(titulo).replace(":", "%3A").replace(",", "%2C"), limpio(texto[-3000:])), flush=True)


def main():
    aqui = os.path.dirname(os.path.abspath(__file__))
    os.chdir(os.path.dirname(aqui))
    sys.path.insert(0, os.getcwd())
    r = unittest.TextTestRunner(verbosity=2 if "-v" in sys.argv else 1).run(unittest.defaultTestLoader.discover(aqui))
    if os.environ.get("GITHUB_ACTIONS"):
        for t, por in r.failures + r.errors:
            _aviso("error", str(t), por)
    return 0 if r.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
