import type {
  CreatedInviteResponse,
  InvitePreview,
  LabelResponse,
  MediaSearchResult,
  MemberResponse,
  RatingResponse,
  TitleResponse,
  WatchlistResponse,
} from '@/api/generated'
import { demoUser, json, type FakeRoutes } from './fakeApi'
import { fakeTitles } from './fakeTitles'

let nextId = 0

function newId(group: string): string {
  nextId += 1
  return `00000000-0000-4000-${group}-${String(nextId).padStart(12, '0')}`
}

/** A made-up watchlist; counts and members can be adjusted per test. */
export function demoWatchlist(
  name: string,
  changes: Partial<WatchlistResponse> = {},
): WatchlistResponse {
  return {
    id: newId('9000'),
    name,
    my_role: 'owner',
    member_count: 1,
    title_counts: { total: 0, want: 0, now: 0, pause: 0, done: 0 },
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...changes,
  }
}

/** A made-up member; the signed-in demo user unless changed. */
export function demoMember(
  changes: Partial<MemberResponse> = {},
): MemberResponse {
  const user = demoUser()
  return {
    user_id: user.id,
    display_name: user.display_name,
    username: user.username,
    default_avatar: null,
    avatar_url: null,
    role: 'owner',
    joined_at: '2026-01-01T00:00:00Z',
    ...changes,
  }
}

/** A name the fake refuses as over the owner's limit. */
export const OVER_LIMIT_NAME = 'One too many'

export interface FakeWatchlistData {
  /** The people of every watchlist (tests use one watchlist at a time). */
  members?: MemberResponse[]
  /** Invites by token, as the preview shows them; accepting adds the watchlist. */
  previews?: Record<string, InvitePreview>
  /** Entries and labels of the watchlists. */
  titles?: TitleResponse[]
  labels?: LabelResponse[]
  /** Everyone's ratings by entry ID, for the entry sheet. */
  ratings?: Record<string, RatingResponse[]>
  /** What the TMDB search finds. */
  media?: MediaSearchResult[]
}

function page<T>(items: T[]) {
  return { total: items.length, limit: 100, offset: 0, items }
}

/** An in-memory backend for the watchlist, member and invite endpoints. */
export function fakeWatchlists(
  initial: WatchlistResponse[],
  data: FakeWatchlistData = {},
): FakeRoutes {
  const watchlists = [...initial]
  let members = [...(data.members ?? [demoMember()])]
  const invites: CreatedInviteResponse[] = []
  const previews = data.previews ?? {}
  const titles = fakeTitles(
    [...(data.titles ?? [])],
    [...(data.labels ?? [])],
    data.ratings,
    data.media,
  )

  return ({ method, path, body }) => {
    const entries = titles({ method, path, body })
    if (entries) {
      return entries
    }
    const url = new URL(path, 'http://site')
    const invite = /^\/api\/v1\/invites\/([^/]+)(\/accept)?$/.exec(url.pathname)
    if (invite) {
      const preview = previews[invite[1]]
      if (!preview) {
        return json(404, { error: { code: 'invite_not_found' } })
      }
      if (!invite[2]) {
        return json(200, preview)
      }
      const joined = demoWatchlist(preview.watchlist_name, {
        id: preview.watchlist_id,
        my_role: 'member',
        member_count: preview.member_count + 1,
      })
      watchlists.push(joined)
      return json(200, joined)
    }
    const match =
      /^\/api\/v1\/watchlists(?:\/([^/]+))?(?:\/(members|invites|owner))?(?:\/([^/]+))?$/.exec(
        url.pathname,
      )
    if (!match) {
      return undefined
    }
    const [, id, part, partId] = match
    if (!id) {
      if (method === 'POST') {
        // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- test double: the page sends a WatchlistCreate
        const { name } = body as { name: string }
        if (name === OVER_LIMIT_NAME) {
          return json(409, { error: { code: 'watchlist_limit_reached' } })
        }
        const watchlist = demoWatchlist(name)
        watchlists.push(watchlist)
        return json(201, watchlist)
      }
      return json(200, page(watchlists))
    }
    const index = watchlists.findIndex((watchlist) => watchlist.id === id)
    if (index < 0) {
      return json(404, { error: { code: 'watchlist_not_found' } })
    }
    const watchlist = watchlists[index]
    if (part === 'members') {
      if (method === 'DELETE') {
        if (partId === demoUser().id) {
          watchlists.splice(index, 1)
        } else {
          members = members.filter((member) => member.user_id !== partId)
          watchlists[index] = { ...watchlist, member_count: members.length }
        }
        return new Response(null, { status: 204 })
      }
      return json(200, page(members))
    }
    if (part === 'owner') {
      // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- test double: the page sends an OwnerTransfer
      const { user_id } = body as { user_id: string }
      members = members.map((member) => ({
        ...member,
        role: member.user_id === user_id ? 'owner' : 'member',
      }))
      watchlists[index] = { ...watchlist, my_role: 'member' }
      return json(200, watchlists[index])
    }
    if (part === 'invites') {
      if (method === 'POST') {
        const token = `token${invites.length + 1}`
        const created = {
          id: newId('b000'),
          created_at: '2026-01-01T00:00:00Z',
          expires_at: '2026-01-08T00:00:00Z',
          token,
          url: `http://localhost:3000/invite/${token}`,
        }
        invites.unshift(created)
        return json(201, created)
      }
      if (method === 'DELETE') {
        invites.splice(
          invites.findIndex((item) => item.id === partId),
          1,
        )
        return new Response(null, { status: 204 })
      }
      return json(
        200,
        page(
          invites.map(({ id: inviteId, created_at, expires_at }) => ({
            id: inviteId,
            created_at,
            expires_at,
          })),
        ),
      )
    }
    if (method === 'PATCH') {
      // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- test double: the page sends a WatchlistUpdate
      const { name } = body as { name: string }
      watchlists[index] = { ...watchlist, name }
      return json(200, watchlists[index])
    }
    if (method === 'DELETE') {
      watchlists.splice(index, 1)
      return new Response(null, { status: 204 })
    }
    return json(200, watchlist)
  }
}
