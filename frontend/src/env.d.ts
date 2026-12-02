// Build-time settings read through import.meta.env (D-031). Extends the types from
// vite/client. Never put secrets here: Vite builds these values into the page.
interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string;
}
