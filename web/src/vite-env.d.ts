/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Language shown when the browser prefers none of ours: "en" or "ru". */
  readonly VITE_DEFAULT_LOCALE?: string
  /** Email for privacy questions, shown in the privacy policy. Not in the repository. */
  readonly VITE_PRIVACY_CONTACT_EMAIL?: string
}
