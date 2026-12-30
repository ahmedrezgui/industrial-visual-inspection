import { render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import { History } from './History'

it('explains empty history', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({
    total: 0, alarms: 0, distribution: [0, 0, 0, 0], detectors: [], events: [],
  })))
  render(<History analytics={false} />)
  expect(await screen.findByText(/Run an inspection/)).toBeVisible()
})

it('rejects inconsistent analytics', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({
    total: 3, alarms: 1, distribution: [0, 0, 0, 0], detectors: [], events: [],
  })))
  render(<History analytics />)
  expect(await screen.findByRole('alert')).toHaveTextContent('History unavailable')
})
