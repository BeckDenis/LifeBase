// The same limits the API checks; the website checks them first to answer at once.

/** Longest display name (DISPLAY_NAME_MAX_LENGTH in the backend). */
export const DISPLAY_NAME_MAX_LENGTH = 100

/** Largest avatar upload (MAX_UPLOAD_BYTES in the backend). */
export const AVATAR_MAX_BYTES = 5 * 1024 * 1024

/** Picture formats the avatar upload accepts. */
export const AVATAR_TYPES = 'image/jpeg,image/png,image/webp'
