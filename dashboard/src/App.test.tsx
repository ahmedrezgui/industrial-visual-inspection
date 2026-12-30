import { render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import App from './App'

it('checks service health before reporting a connection', async () => {
  const health = { status: 'ok', environment: 'test', version: '0.1.0' }
  const request = vi.fn().mockResolvedValue(Response.json(health))
  vi.stubGlobal('fetch', request)
  render(<App />)
  expect(screen.getByRole('status')).toHaveTextContent('Checking API')
  expect(await screen.findByRole('button', { name: 'API online' })).toBeVisible()
  expect(request).toHaveBeenCalledWith('/api/v1/health', expect.objectContaining({
    signal: expect.any(AbortSignal),
  }))
})

it.each([
  Response.json({ status: 'ok' }),
  Response.json({}, { status: 503 }),
  new Response('<html>'),
])('does not report success for invalid or unsuccessful responses', async (response) => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response))
  render(<App />)
  expect(await screen.findByRole('button', { name: 'API unavailable' })).toBeVisible()
})
