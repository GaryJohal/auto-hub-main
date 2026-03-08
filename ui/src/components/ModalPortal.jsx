import { useEffect } from 'react';
import { createPortal } from 'react-dom';

export default function ModalPortal({ children }) {
  useEffect(() => {
    const originalOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    return () => {
      document.body.style.overflow = originalOverflow;
    };
  }, []);

  return createPortal(children, document.body);
}