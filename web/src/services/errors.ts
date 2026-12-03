export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    /** Structured `detail` some errors carry, e.g. `{message, missing}` or `{message, person_id}`. */
    public detail: Record<string, unknown> | null = null,
  ) {
    super(message)
  }
}
