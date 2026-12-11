import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { demoUser, fakeApi, type ApiCall } from '@/test/fakeApi'
import { demoLabel, demoTitle } from '@/test/fakeTitles'
import { demoWatchlist, fakeWatchlists } from '@/test/fakeWatchlists'
import { renderRoute } from '@/test/render'

const watchlist = demoWatchlist('Movie night', {
  title_counts: { total: 1, want: 1, now: 0, pause: 0, done: 0 },
})

async function openLabels() {
  const cinema = demoLabel(watchlist.id, 'cinema', { color: 'blue' })
  const entry = demoTitle(watchlist.id, 'Demo Film', { labels: [cinema] })
  const calls = fakeApi(
    demoUser(),
    fakeWatchlists([watchlist], { titles: [entry], labels: [cinema] }),
  )
  const events = userEvent.setup()
  renderRoute(`/watchlist/${watchlist.id}`)
  await events.click(
    await screen.findByRole('button', { name: 'Watchlist actions' }),
  )
  await events.click(await screen.findByRole('menuitem', { name: 'Labels' }))
  const dialog = await screen.findByRole('dialog')
  await within(dialog).findByText('# cinema')
  return { calls, events, dialog }
}

function sent(calls: ApiCall[], method: string): unknown[] {
  return calls
    .filter((call) => call.method === method && call.path.includes('label'))
    .map((call) => call.body)
}

describe('the labels of a watchlist', () => {
  it('creates a label with a colour', async () => {
    const { calls, events, dialog } = await openLabels()
    await events.type(within(dialog).getByLabelText('Name'), 'weekend')
    await events.click(within(dialog).getByRole('radio', { name: 'Green' }))
    await events.click(
      within(dialog).getByRole('button', { name: 'Add label' }),
    )
    expect(await within(dialog).findByText('# weekend')).toBeInTheDocument()
    expect(sent(calls, 'POST')).toEqual([{ name: 'weekend', color: 'green' }])
    // The form is empty again for the next one.
    expect(within(dialog).getByLabelText('Name')).toHaveValue('')
  })

  it('renames a label everywhere it is used', async () => {
    const { calls, events, dialog } = await openLabels()
    await events.click(
      within(dialog).getByRole('button', { name: 'Edit “cinema”' }),
    )
    const name = within(dialog).getByDisplayValue('cinema')
    await events.clear(name)
    await events.type(name, 'big screen')
    await events.click(within(dialog).getByRole('button', { name: 'Save' }))
    expect(await within(dialog).findByText('# big screen')).toBeInTheDocument()
    expect(sent(calls, 'PATCH')).toEqual([{ name: 'big screen' }])
    await events.keyboard('{Escape}')
    const card = await screen.findByRole('article')
    await waitFor(() => expect(card).toHaveTextContent('# big screen'))
  })

  it('changes only the colour', async () => {
    const { calls, events, dialog } = await openLabels()
    await events.click(
      within(dialog).getByRole('button', { name: 'Edit “cinema”' }),
    )
    const colours = within(dialog).getAllByRole('radiogroup')[0]
    expect(within(colours).getByRole('radio', { name: 'Blue' })).toBeChecked()
    await events.click(within(colours).getByRole('radio', { name: 'Pink' }))
    await events.click(within(dialog).getByRole('button', { name: 'Save' }))
    await waitFor(() =>
      expect(sent(calls, 'PATCH')).toEqual([{ color: 'pink' }]),
    )
  })

  it('cancels editing', async () => {
    const { calls, events, dialog } = await openLabels()
    await events.click(
      within(dialog).getByRole('button', { name: 'Edit “cinema”' }),
    )
    await events.click(within(dialog).getByRole('button', { name: 'Cancel' }))
    expect(within(dialog).getByText('# cinema')).toBeInTheDocument()
    expect(sent(calls, 'PATCH')).toEqual([])
  })

  it('refuses a name the watchlist already has', async () => {
    const { events, dialog } = await openLabels()
    await events.type(within(dialog).getByLabelText('Name'), 'cinema')
    await events.click(
      within(dialog).getByRole('button', { name: 'Add label' }),
    )
    expect(await within(dialog).findByRole('alert')).toHaveTextContent(
      'This list already has a label with this name.',
    )
  })

  it('deletes a label after confirming; the entries stay', async () => {
    const { calls, events, dialog } = await openLabels()
    await events.click(
      within(dialog).getByRole('button', { name: 'Delete “cinema”' }),
    )
    const confirm = await screen.findByRole('alertdialog')
    expect(confirm).toHaveTextContent('Delete the label “cinema”?')
    await events.click(within(confirm).getByRole('button', { name: 'Delete' }))
    expect(
      await within(dialog).findByText('No labels yet.'),
    ).toBeInTheDocument()
    expect(sent(calls, 'DELETE')).toHaveLength(1)
    await events.keyboard('{Escape}')
    const card = await screen.findByRole('article')
    await waitFor(() => expect(card).not.toHaveTextContent('cinema'))
    expect(card).toHaveTextContent('Demo Film')
  })
})
