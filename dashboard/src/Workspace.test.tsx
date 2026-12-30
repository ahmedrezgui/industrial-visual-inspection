import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'
import { Workspace } from './Workspace'

it('previews an image locally, shows decoded dimensions and releases it on removal', async () => {
  const user = userEvent.setup()
  const revoke = vi.fn()
  vi.stubGlobal('URL', { createObjectURL: () => 'blob:preview', revokeObjectURL: revoke })
  const request = vi.fn().mockResolvedValue(Response.json([]))
  vi.stubGlobal('fetch', request)
  render(<Workspace />)
  expect(screen.getByText('No results available')).toBeVisible()
  const file = new File(['sample'], 'bearing.png', { type: 'image/png' })
  await user.upload(screen.getByLabelText('Product image'), file)
  const preview = screen.getByAltText('Preview of bearing.png')
  expect(screen.getByText('Loading preview…')).toBeVisible()
  Object.defineProperties(preview, {
    naturalWidth: { value: 640 },
    naturalHeight: { value: 480 },
  })
  fireEvent.load(preview)
  expect(screen.getByText('640 × 480 px')).toBeVisible()
  expect(screen.getByText('PNG')).toBeVisible()
  expect(await screen.findByText(/No models loaded/)).toBeVisible()
  expect(request).toHaveBeenCalledTimes(1)
  expect(request).toHaveBeenCalledWith('/api/v1/models', expect.anything())
  await user.click(screen.getByRole('button', { name: 'Remove image' }))
  expect(screen.queryByText('bearing.png')).not.toBeInTheDocument()
  expect(revoke).toHaveBeenCalledWith('blob:preview')
})

it('rejects unsupported, multiple and oversized files dropped into the viewer', () => {
  render(<Workspace />)
  const target = screen.getByText('Drop a product image here')
  const file = new File(['text'], 'notes.txt', { type: 'text/plain' })
  const large = new File([new Uint8Array(10 * 1024 * 1024 + 1)], 'large.jpg', { type: 'image/jpeg' })
  fireEvent.drop(target, { dataTransfer: { files: [file] } })
  expect(screen.getByRole('alert')).toHaveTextContent('PNG or JPEG')
  fireEvent.drop(target, { dataTransfer: { files: [file, large] } })
  expect(screen.getByRole('alert')).toHaveTextContent('one image')
  fireEvent.drop(target, { dataTransfer: { files: [large] } })
  expect(screen.getByRole('alert')).toHaveTextContent('10 MB')
})

it('clears undecodable images and offers another selection', () => {
  vi.stubGlobal('URL', { createObjectURL: () => 'blob:broken', revokeObjectURL: vi.fn() })
  render(<Workspace />)
  const file = new File(['broken'], 'bad.jpg', { type: 'image/jpeg' })
  fireEvent.change(screen.getByLabelText('Product image'), { target: { files: [file] } })
  fireEvent.error(screen.getByAltText('Preview of bad.jpg'))
  expect(screen.getByRole('alert')).toHaveTextContent('Cannot decode')
  expect(screen.getByRole('button', { name: 'Browse files' })).toBeVisible()
})
