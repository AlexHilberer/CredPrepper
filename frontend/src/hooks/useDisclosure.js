import { useEffect, useState } from 'react';

/** Open once the user opens it or `isForced` turns true, and stays open so a field being cleared does not collapse under the cursor. */
export default function useDisclosure(isForced) {
  const [isOpened, setIsOpened] = useState(false);
  useEffect(() => {
    if (isForced) setIsOpened(true);
  }, [isForced]);
  return { isOpen: isOpened || isForced, open: () => setIsOpened(true) };
}
