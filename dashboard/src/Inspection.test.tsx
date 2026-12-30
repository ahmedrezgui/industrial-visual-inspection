import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'
import { Inspection } from './Inspection'

it('reports a rejected upload and supports retry with the selected model', async () => {
  const user = userEvent.setup()
  const model = { id: 'part/v1', method: 'v1', category: 'part', artifact_sha256: 'example' }
  const png = 'data:image/png;base64,iVBORw0KGgo='
  const result = { ...model, anomalous: true, thresholds: { image: 2, pixel: 3 }, score: 5,
    mask: png, heatmap: png, overlay: png, flagged_pixels: 2 }
  const request = vi.fn().mockResolvedValueOnce(Response.json([model]))
    .mockResolvedValueOnce(Response.json({ message: 'Invalid image' }, { status: 422 }))
    .mockResolvedValueOnce(Response.json(result))
  vi.stubGlobal('fetch', request)
  const update = vi.fn()
  const file = new File(['data'], 'part.png', { type: 'image/png' })
  render(<Inspection file={file} update={update} result={null} />)
  const run = await screen.findByRole('button', { name: 'Run inspection' })
  await user.click(run)
  expect(await screen.findByRole('alert')).toHaveTextContent('Invalid image')
  await user.click(run)
  expect(request).toHaveBeenLastCalledWith('/api/v1/predict?model=part%2Fv1', expect.objectContaining({ body: file }))
  expect(update).toHaveBeenLastCalledWith(result)
})
