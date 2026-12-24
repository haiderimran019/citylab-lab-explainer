// The whole app against the mock API, used the way a patient would use it.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import App from '../App'
import { api } from '../api'
import { ApiError } from '../apiError'
import { ToastProvider } from '../components/ui/Toast'
import { saveFile } from '../lib/download'

vi.mock('../lib/download', () => ({ saveFile: vi.fn() }))

function open(id?: string) {
  if (id) window.location.hash = `#/p/${id}`
  render(
    <ToastProvider>
      <App />
    </ToastProvider>,
  )
  return userEvent.setup()
}

const results = async () => within(await screen.findByRole('region', { name: 'Test results' }))

describe('reading a report', () => {
  it('shows the urgent warning and the status of each test', async () => {
    open('P004')
    const table = await results()
    expect(table.getAllByText('Urgent').length).toBeGreaterThan(0)
    expect(table.getAllByText('Low').length).toBeGreaterThan(0)
    expect(screen.getByRole('alert')).toHaveTextContent(/doctor/i)
  })

  it('shows statuses before the explanations have loaded', async () => {
    vi.spyOn(api, 'explain').mockReturnValue(new Promise(() => undefined))
    open('P004')
    expect((await results()).getAllByText('Urgent').length).toBeGreaterThan(0)
  })

  it('keeps the statuses when the explanations fail', async () => {
    vi.spyOn(api, 'explain').mockRejectedValue(new ApiError('Please wait a moment.', 'rate_limited', 429, 'r1', 5))
    open('P004')
    expect((await screen.findAllByText('Please wait a moment.')).length).toBeGreaterThan(0)
    expect((await results()).getAllByText('Urgent').length).toBeGreaterThan(0)
  })

  it('says it cannot classify a test the lab has no range for', async () => {
    open('P006')
    expect((await results()).getAllByText(/classif/i).length).toBeGreaterThan(0)
  })

  it('asks for the missing sex, then checks again with the answer', async () => {
    const analysis = vi.spyOn(api, 'analysis')
    const user = open('P012')
    expect(await screen.findByText('We need a little more information')).toBeInTheDocument()
    await user.click(screen.getByRole('radio', { name: 'Female' }))
    await user.click(screen.getByRole('button', { name: /check again|re-?check/i }))
    await waitFor(() => expect(analysis).toHaveBeenLastCalledWith('P012', expect.objectContaining({ sex: 'Female' }), expect.anything()))
    expect((await results()).getAllByText('High').length).toBeGreaterThan(0)
  })

  it('explains a failed load and lets the user retry', async () => {
    const analysis = vi.spyOn(api, 'analysis').mockRejectedValueOnce(new ApiError('Cannot reach the server.', 'network_error', 0, null))
    const user = open('P004')
    expect(await screen.findByText('Cannot reach the server.')).toBeInTheDocument()
    analysis.mockRestore()
    await user.click(screen.getByRole('button', { name: /try again|retry/i }))
    expect((await results()).getAllByText('Urgent').length).toBeGreaterThan(0)
  })
})

describe('exporting', () => {
  it('saves the open report, with the details the user filled in', async () => {
    const exportReport = vi.spyOn(api, 'exportReport')
    const user = open('P004')
    await results()
    await user.click(screen.getByRole('button', { name: 'Export' }))
    await user.click(screen.getByRole('menuitem', { name: 'Hospital data (FHIR)' }))
    expect(exportReport).toHaveBeenCalledWith({ patient_id: 'P004', report_text: null, age: null, sex: null }, 'fhir')
    await waitFor(() => expect(saveFile).toHaveBeenCalledWith(expect.objectContaining({ name: 'lab-results-P004.fhir.json' })))
  })

  it('tells the user when it fails', async () => {
    vi.spyOn(api, 'exportReport').mockRejectedValue(new ApiError('Something went wrong on our side.', 'internal_error', 500, 'r2'))
    const user = open('P004')
    await results()
    await user.click(screen.getByRole('button', { name: 'Export' }))
    await user.click(screen.getByRole('menuitem', { name: 'Spreadsheet (CSV)' }))
    expect(await screen.findByText('Something went wrong on our side.')).toBeInTheDocument()
  })
})
