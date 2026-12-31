import type { FaceLandmarkerResult } from '@mediapipe/tasks-vision'
import { expect, test } from 'vitest'
import { direction } from './direction'

type Head = { yaw?: number; pitch?: number; distance?: number; eyes?: Record<string, number> }

/** What the model answers for heads turned by these degrees. */
function seen(...heads: Head[]) {
  const matrix = ({ yaw = 0, pitch = 0, distance = 50 }: Head) => {
    const [y, p] = [yaw, pitch].map((angle) => (angle * Math.PI) / 180)
    const data = new Array<number>(16).fill(0)
    data[8] = Math.sin(y) * Math.cos(p)
    data[9] = -Math.sin(p)
    data[10] = Math.cos(y) * Math.cos(p)
    data[14] = -distance
    return { rows: 4, columns: 4, data }
  }
  return {
    faceLandmarks: [],
    facialTransformationMatrixes: heads.map(matrix),
    faceBlendshapes: heads.map(({ eyes = {} }) => ({
      headIndex: 0,
      headName: '',
      categories: Object.entries(eyes).map(([categoryName, score]) => ({
        categoryName,
        score,
        index: 0,
        displayName: '',
      })),
    })),
  } as FaceLandmarkerResult
}

test('no face has no direction', () => {
  expect(direction(seen())).toBeNull()
})

test('the head and the eyes add up sideways', () => {
  const right = { eyeLookOutRight: 0.8, eyeLookInLeft: 0.8 }
  const left = { eyeLookOutLeft: 1, eyeLookInRight: 1 }
  expect(direction(seen({ yaw: 10, eyes: right }))?.sideways).toBeCloseTo(29, 0)
  expect(direction(seen({ yaw: -10, eyes: left }))?.sideways).toBeCloseTo(-45)
})

test('a lowered head counts fully, although the model says that the eyes look up', () => {
  const up = { eyeLookUpLeft: 0.5, eyeLookUpRight: 0.5 }
  expect(direction(seen({ pitch: 38, eyes: up }))?.down).toBeCloseTo(38)
})

test('with two people, the nearest one counts', () => {
  expect(
    direction(seen({ yaw: 40, distance: 90 }, { yaw: 5, distance: 45 }))?.sideways,
  ).toBeCloseTo(5)
})
