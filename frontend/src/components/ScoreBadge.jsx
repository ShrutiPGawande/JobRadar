export default function ScoreBadge({ score }) {
  const color = score >= 80
    ? 'bg-green-100 text-green-800'
    : score >= 60
    ? 'bg-yellow-100 text-yellow-800'
    : 'bg-gray-100 text-gray-600'
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5
      rounded-full text-sm font-medium ${color}`}>
      {score}% match
    </span>
  )
}
