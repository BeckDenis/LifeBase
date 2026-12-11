/** Limits the API enforces, mirrored so forms can stop too long input early. */
export const WATCHLIST_NAME_MAX_LENGTH = 100

export const TITLE_MAX_LENGTH = 300
export const NOTE_MAX_LENGTH = 2000
export const LABEL_NAME_MAX_LENGTH = 50

/** One request shows every watchlist: owners have at most 50, members rarely more. */
export const WATCHLISTS_PAGE = { limit: 100 } as const
