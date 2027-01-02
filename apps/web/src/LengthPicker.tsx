type Props = {
  legend: string
  name: string
  lengths: number[]
  defaultValue: number
  onPick?: (minutes: number) => void
}

/** How long an interview is, in minutes. */
export default function LengthPicker({ legend, name, lengths, defaultValue, onPick }: Props) {
  return (
    <fieldset className="lengths">
      <legend>{legend}</legend>
      <div>
        {lengths.map((minutes) => (
          <label key={minutes}>
            <input
              type="radio"
              name={name}
              value={minutes}
              defaultChecked={minutes === defaultValue}
              onChange={() => onPick?.(minutes)}
            />
            {minutes}
            <span className="visually-hidden"> minutes</span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}
