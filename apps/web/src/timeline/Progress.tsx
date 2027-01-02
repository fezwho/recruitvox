import './timeline.css'

type Props = { parts: { title: string; minutes: number }[]; current: string | undefined }

/** How far the call is. The name of the part is next to it, so this is only a picture. */
export default function Progress({ parts, current }: Props) {
  const now = parts.findIndex(({ title }) => title === current)
  return (
    <ol className="progress" aria-hidden="true">
      {parts.map(({ title, minutes }, index) => (
        <li
          key={title}
          style={{ flexGrow: minutes }}
          data-state={index === now ? 'now' : index < now ? 'done' : undefined}
        />
      ))}
    </ol>
  )
}
