"""ASTRID Windows output only. Send 48 kHz mono PCM to the parent via stdout."""
import audioop
import sys
import pyaudiowpatch as audio

with audio.PyAudio() as api:
    source=api.get_default_wasapi_loopback()
    channels=int(source['maxInputChannels'])
    rate=int(source['defaultSampleRate'])
    size=rate//25
    if not source.get('isLoopbackDevice') or channels<1:
        raise RuntimeError('No loopback source')
    state=None
    with api.open(format=audio.paInt16,channels=channels,rate=rate,input=True,input_device_index=source['index'],frames_per_buffer=size) as stream:
        while True:
            buf=stream.read(size,exception_on_overflow=False)
            if channels>2:
                import array
                a=array.array('h',buf)
                buf=a[::channels].tobytes()
            elif channels==2:
                buf=audioop.tomono(buf,2,.5,.5)
            if rate!=48000:
                buf,state=audioop.ratecv(buf,2,1,rate,48000,state)
            sys.stdout.buffer.write(buf)
            sys.stdout.buffer.flush()

