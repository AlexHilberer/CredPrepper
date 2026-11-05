export default function RetiredChip({ isRetired }) {
  return isRetired ? (
    <span className="chip chip-danger">Retired</span>
  ) : (
    <span className="chip chip-success">Active</span>
  );
}
