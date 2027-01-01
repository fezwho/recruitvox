import type { FaceLandmarkerResult } from '@mediapipe/tasks-vision'
import type { Direction } from './moments'

const DEGREES = 180 / Math.PI
// The model's number for turned eyes grows fast and then flattens. Measured with a 3D head whose
// eyes turn to a known angle: 10 degrees gives 0.5, 20 gives 0.8 and 30 gives 0.94.
const eyeAngle = (score: number) =>
  Math.sign(score) * Math.min(35, -12 * Math.log(1 - Math.min(0.99, Math.abs(score))))

/**
 * Where the nearest face looks. Sideways is the head plus the eyes in it. Up and down is the head
 * alone: with a lowered head the model says that the eyes look up, which hid a phone in the lap.
 */
export function direction(result: FaceLandmarkerResult): Direction | null {
  const heads = result.facialTransformationMatrixes.map(({ data }) => data)
  if (!heads.length) return null
  // Number 14 is how far away the head is. In front of the camera it is negative.
  const nearest = heads.reduce((best, head, i) => (head[14] > heads[best][14] ? i : best), 0)
  const head = heads[nearest]
  // Only the four numbers about eyes going sideways. The model also estimates smiles and frowns, and
  // RecruitVox doesn't look at those.
  const eye = (name: string) =>
    result.faceBlendshapes[nearest]?.categories.find(({ categoryName }) => categoryName === name)
      ?.score ?? 0
  const sideways =
    eye('eyeLookOutRight') + eye('eyeLookInLeft') - eye('eyeLookOutLeft') - eye('eyeLookInRight')
  return {
    sideways: Math.atan2(head[8], head[10]) * DEGREES + eyeAngle(sideways / 2),
    down: Math.asin(Math.max(-1, Math.min(1, -head[9]))) * DEGREES,
  }
}
