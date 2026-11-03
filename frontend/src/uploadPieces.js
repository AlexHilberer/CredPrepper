const ATTEMPTS = 3;

/** Sends `file` piece by piece through `send(index, blob)`, retrying a piece a few times; reports the sent fraction; returns the piece count. */
export async function uploadPieces(file, { pieceSize, send, onProgress = () => {}, isCancelled = () => false }) {
  const count = Math.max(1, Math.ceil(file.size / pieceSize));
  for (let index = 0; index < count; index += 1) {
    if (isCancelled()) throw new Error('The upload was cancelled.');
    const piece = file.slice(index * pieceSize, (index + 1) * pieceSize);
    for (let attempt = 1; ; attempt += 1) {
      try {
        await send(index, piece);
        break;
      } catch (error) {
        if (attempt === ATTEMPTS || error.status === 400 || error.status === 404) throw error;
      }
    }
    onProgress((index + 1) / count);
  }
  return count;
}
