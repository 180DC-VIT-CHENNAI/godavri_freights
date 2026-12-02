class VoiceError(RuntimeError):
    pass


def narrate(text: str) -> bytes:
    raise NotImplementedError
