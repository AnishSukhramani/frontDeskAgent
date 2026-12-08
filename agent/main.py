import os

from config import Settings, load_settings
from logging_setup import configure_logging


def export_runtime_env(settings: Settings) -> None:
    os.environ["LIVEKIT_URL"] = settings.livekit_url
    os.environ["LIVEKIT_API_KEY"] = settings.livekit_api_key.get_secret_value()
    os.environ["LIVEKIT_API_SECRET"] = settings.livekit_api_secret.get_secret_value()
    os.environ["OPENAI_API_KEY"] = settings.openai_api_key.get_secret_value()


def main() -> None:
    configure_logging()
    settings = load_settings()
    export_runtime_env(settings)
    from local_client import start_local_client

    start_local_client()
    from livekit.agents import AgentServer, cli

    from orchestration.session import entrypoint

    server = AgentServer(
        ws_url=settings.livekit_url,
        api_key=settings.livekit_api_key.get_secret_value(),
        api_secret=settings.livekit_api_secret.get_secret_value(),
        initialize_process_timeout=60.0,
    )
    server.rtc_session(entrypoint)
    cli.run_app(server)


if __name__ == "__main__":
    main()
