import { useEffect, useState } from 'react'

/** How loud the microphone is right now, from 0 to 1. */
export function useMicrophoneLevel(stream: MediaStream | null): number {
  const [level, setLevel] = useState(0)

  useEffect(() => {
    if (!stream) return
    const context = new AudioContext()
    const analyser = context.createAnalyser()
    context.createMediaStreamSource(stream).connect(analyser)
    const samples = new Float32Array(analyser.fftSize)

    const timer = setInterval(() => {
      analyser.getFloatTimeDomainData(samples)
      const loudness = Math.sqrt(samples.reduce((sum, s) => sum + s * s, 0) / samples.length)
      // Normal speech is about 0.05 to 0.2, so scale it to fill the meter.
      setLevel(Math.min(loudness * 6, 1))
    }, 100)

    return () => {
      clearInterval(timer)
      void context.close()
    }
  }, [stream])

  return level
}
