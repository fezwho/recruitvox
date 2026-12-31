import type { FaceLandmarker } from '@mediapipe/tasks-vision'
import wasmLoaderPath from '@mediapipe/tasks-vision/vision_wasm_internal.js?url'
import wasmBinaryPath from '@mediapipe/tasks-vision/vision_wasm_internal.wasm?url'
import { direction } from './direction'
import modelAssetPath from './face_landmarker.task?url'
import { MomentFinder, type Moment } from './moments'

const PAUSE = 300 // milliseconds between two pictures

type Watcher = {
  onWorking: () => void
  onMoment: (moment: Moment) => void
  onFace: (visible: boolean) => void
}

let loading: Promise<FaceLandmarker> | undefined

/** Downloads the model, which is about 7 MB. Called early, so that it's ready for the call. */
export function loadFaceModel(): Promise<FaceLandmarker> {
  loading ??= import('@mediapipe/tasks-vision').then(({ FaceLandmarker }) =>
    FaceLandmarker.createFromOptions(
      { wasmLoaderPath, wasmBinaryPath },
      {
        baseOptions: { modelAssetPath, delegate: 'CPU' },
        runningMode: 'VIDEO',
        numFaces: 2,
        outputFaceBlendshapes: true,
        outputFacialTransformationMatrixes: true,
      },
    ),
  )
  // Try again next time.
  loading.catch(() => (loading = undefined))
  return loading
}

/**
 * Looks at the candidate's camera a few times a second, on their own computer. The pictures are
 * never kept or sent.
 *
 * Returns a function that stops, and reports what was still going on.
 */
export function watchCamera(camera: MediaStreamTrack, watcher: Watcher): () => void {
  const video = document.createElement('video')
  video.muted = true
  video.srcObject = new MediaStream([camera])
  const finder = new MomentFinder()
  let timer: ReturnType<typeof setTimeout> | undefined
  let stopped = false
  let lastFace = 0

  async function begin() {
    const model = await loadFaceModel()
    await video.play()
    if (stopped) return
    look()
    watcher.onWorking()

    function look() {
      const time = performance.now()
      const onPage = document.visibilityState === 'visible' && document.hasFocus()
      let faces = 1
      let looking = null
      // Browsers stop drawing the camera on a hidden page, so there is nothing to look at.
      if (onPage) {
        const result = model.detectForVideo(video, time)
        faces = result.faceLandmarks.length
        looking = direction(result)
        if (faces || !lastFace) lastFace = time
        watcher.onFace(time - lastFace < 2000)
      }
      finder.add({ time, onPage, faces, looking }).forEach(watcher.onMoment)
      // A slow computer looks less often, so that the call itself stays smooth.
      timer = setTimeout(look, Math.max(PAUSE, 4 * (performance.now() - time)))
    }
  }

  begin().catch((error) => console.error('Could not watch the camera', error))

  return () => {
    stopped = true
    clearTimeout(timer)
    video.srcObject = null
    finder.finish().forEach(watcher.onMoment)
  }
}
