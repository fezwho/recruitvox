import type { ComponentProps } from 'react'

type FieldProps = ComponentProps<'input'> & { label: string; name: string; hint?: string }

export default function Field({ label, hint, ...input }: FieldProps) {
  const hintId = hint && `${input.name}-hint`
  return (
    <div className="field">
      <label htmlFor={input.name}>{label}</label>
      <input id={input.name} aria-describedby={hintId} required {...input} />
      {hint ? (
        <p id={hintId} className="muted">
          {hint}
        </p>
      ) : null}
    </div>
  )
}

export function NewPassword() {
  return (
    <Field
      label="Password"
      name="password"
      type="password"
      autoComplete="new-password"
      minLength={15}
      maxLength={128}
      hint="At least 15 characters. Four or five random words work well."
    />
  )
}
