// The whole app against the mock API, used the way a patient would use it.
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import App from '../App'
import { api } from '../api'
import { ApiError } from '../apiError'
import { ToastProvider } from '../components/ui/Toast'
import { saveFile } from '../lib/download'
import { setLang } from '../lib/i18n'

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

describe('comparing with an earlier report', () => {
  const OLDER = 'Name: Diana Prince\nAge: 41\nSex: Female\nHb: 12.4 g/dL'

  async function compareWith(text: string, id = 'P004') {
    const user = open(id)
    await results()
    await user.click(screen.getByRole('button', { name: 'Compare' }))
    const sheet = within(screen.getByRole('dialog', { name: 'Compare with an earlier report' }))
    await user.click(sheet.getByRole('textbox'))
    await user.paste(text)
    await user.click(sheet.getByRole('button', { name: 'Compare reports' }))
    return { user, sheet }
  }
  const card = async () => within(await screen.findByRole('region', { name: 'Compare with an earlier report' }))

  it('shows both values, both statuses and what changed', async () => {
    const compare = vi.spyOn(api, 'compare')
    await compareWith(OLDER)
    const shown = await card()
    expect(shown.getByText('12.4')).toBeInTheDocument()
    expect(shown.getByText('6.5')).toBeInTheDocument()
    expect(shown.getByText('Went down by 5.9 g/dL. Moved from Normal to Urgent.')).toBeInTheDocument()
    expect(shown.getByText('Only in this report').parentElement).toHaveTextContent('Platelet Count')
    expect(shown.getByText('Only in the earlier report').parentElement).toHaveTextContent('TSH')
    expect(shown.getByText('Not compared').parentElement).toHaveTextContent(/units can't be converted/)
    expect(shown.queryByText(/could not check/)).not.toBeInTheDocument()
    expect(compare).toHaveBeenCalledWith(
      { current: { patient_id: 'P004', report_text: null, age: null, sex: null }, earlier: { patient_id: null, report_text: OLDER, age: null, sex: null } },
      'en',
    )
  })

  it('says why another patient’s report is refused, and keeps the text', async () => {
    const { sheet } = await compareWith('Name: Nancy Drew\nHb: 12.4 g/dL')
    expect(await sheet.findByText(/different patients.*Privacy/)).toBeInTheDocument()
    expect(sheet.getByRole('textbox')).toHaveValue('Name: Nancy Drew\nHb: 12.4 g/dL')
    expect(screen.queryByRole('region', { name: 'Compare with an earlier report' })).not.toBeInTheDocument()
  })

  it('warns when there was no name to check, and can be removed', async () => {
    const { user } = await compareWith('Sex: Female\nHb: 12.4 g/dL')
    const shown = await card()
    expect(shown.getByText(/could not check that they are the same person/)).toBeInTheDocument()
    await user.click(shown.getByRole('button', { name: 'Remove comparison' }))
    expect(screen.queryByRole('region', { name: 'Compare with an earlier report' })).not.toBeInTheDocument()
  })

  it('asks for a sex missing from the earlier report, then compares again', async () => {
    const { user } = await compareWith('Name: Diana Prince\nHb: 12.4 g/dL')
    const shown = await card()
    expect(shown.getByText(/until the age or sex is known/)).toBeInTheDocument()
    await user.click(shown.getByRole('radio', { name: 'Female' }))
    await user.click(shown.getByRole('button', { name: 'Re-check' }))
    expect(await shown.findByText(/Moved from Normal to Urgent/)).toBeInTheDocument()
  })

  it('is asked for again in Urdu when the language changes', async () => {
    await compareWith(OLDER)
    await card()
    act(() => setLang('ur'))
    try {
      const shown = within(await screen.findByRole('region', { name: 'پرانی رپورٹ سے موازنہ کریں' }))
      expect(await shown.findByText(/کی کمی ہوئی/)).toBeInTheDocument()
      expect(shown.getByText('صرف اس رپورٹ میں')).toBeInTheDocument()
    } finally {
      act(() => setLang('en'))
    }
  })

  it('goes away when another report is opened', async () => {
    await compareWith(OLDER)
    await card()
    act(() => {
      window.location.hash = '#/p/P006'
      window.dispatchEvent(new HashChangeEvent('hashchange'))
    })
    expect((await results()).getAllByText(/classif/i).length).toBeGreaterThan(0)
    expect(screen.queryByRole('region', { name: 'Compare with an earlier report' })).not.toBeInTheDocument()
  })

  it('offers the stored report when the open one is a pasted report of the same person', async () => {
    const pasted = await api.analyze({ report_text: OLDER, age: null, sex: null })
    vi.spyOn(api, 'analyze').mockResolvedValue({ ...pasted, patient: { ...pasted.patient, name: 'Diana Prince' } })
    const compare = vi.spyOn(api, 'compare')
    const user = open()
    await user.click((await screen.findAllByRole('button', { name: 'Add a report' }))[0])
    await user.click(within(screen.getByRole('dialog', { name: 'Add a report' })).getByRole('textbox'))
    await user.paste(OLDER)
    await user.click(screen.getByRole('button', { name: 'Analyze report' }))
    await results()
    await user.click(screen.getByRole('button', { name: 'Compare' }))
    await user.click(await screen.findByRole('button', { name: 'Use the stored report (Diana Prince, P004)' }))
    await waitFor(() => expect(compare.mock.calls[0][0]).toMatchObject({ current: { report_text: OLDER }, earlier: { patient_id: 'P004', report_text: null } }))
  })
})
