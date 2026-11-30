from marvin.logging_config import configure_logging
from marvin.single_instance import garantir_instancia_unica


def main():
    configure_logging()

    # Verifica antes de importar o app: assim uma segunda
    # instancia nao chega a abrir banco, bandeja nem extensoes.
    if not garantir_instancia_unica():
        return

    from marvin.main import MarvinCompanion

    MarvinCompanion().run()


if __name__ == "__main__":
    main()
