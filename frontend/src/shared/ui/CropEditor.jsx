import { useEffect, useRef, useState } from 'react';
import { api } from '../lib/api.js';
import { boxBetween, clampBox, dragBox, isWholeImage, MIN_SIZE, sameBox } from '../lib/cropBox.js';
import useAction from '../hooks/useAction.js';
import ErrorNote from './ErrorNote.jsx';

const HANDLES = ['nw', 'n', 'ne', 'e', 'se', 's', 'sw', 'w'];
const NUDGE = 4;

function cropped(picture, box) {
  const canvas = document.createElement('canvas');
  canvas.width = Math.round(box.width);
  canvas.height = Math.round(box.height);
  canvas.getContext('2d').drawImage(picture, box.x, box.y, box.width, box.height, 0, 0, canvas.width, canvas.height);
  const type = /\.png(\?|$)/i.test(picture.src) ? 'image/png' : 'image/jpeg';
  return new Promise((resolve, reject) =>
    canvas.toBlob(
      blob =>
        blob
          ? resolve(new File([blob], `crop.${type.slice(6)}`, { type }))
          : reject(new Error('The picture could not be cut.')),
      type,
      0.92,
    ),
  );
}

/** Drag a box over a picture in place; Apply uploads the cut copy and hands back its link. */
export default function CropEditor({ url, onApply, onClose }) {
  const picture = useRef(null);
  const stage = useRef(null);
  const drag = useRef(null);
  const [size, setSize] = useState(null);
  const [box, setBox] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [imageUrl, setImageUrl] = useState(null);
  const initial = useRef(null);
  const root = useRef(null);
  const guard = useRef({ isPending: false, isBusy: false });

  useEffect(() => {
    let isCurrent = true;
    // A failed lookup only means the crop cannot be widened, so the picture itself is cropped again.
    api
      .cropSource(url)
      .catch(() => ({}))
      .then(source => {
        if (!isCurrent) return;
        const original = source.original ?? url;
        const image = new Image();
        image.onload = () => {
          if (!isCurrent) return;
          picture.current = image;
          const natural = { width: image.naturalWidth, height: image.naturalHeight };
          setSize(natural);
          setImageUrl(original);
          if (source.box) {
            const [x, y, width, height] = source.box;
            initial.current = clampBox({ x, y, width, height }, natural);
            setBox(initial.current);
          }
        };
        image.onerror = () => isCurrent && setLoadError(new Error('The picture could not be loaded.'));
        image.src = original;
      });
    return () => {
      isCurrent = false;
    };
  }, [url]);

  const apply = useAction({ label: 'Cropping the picture' }, async () => {
    const file = await cropped(picture.current, box);
    const { url: newUrl } = await api.uploadImage(file, {
      original: imageUrl,
      box: [box.x, box.y, box.width, box.height],
    });
    onApply(newUrl);
    onClose();
  });

  useEffect(() => {
    // A pending crop is applied first when the person saves, so Save never needs an Apply click before it.
    async function applyThen(proceed) {
      if (await apply.run()) requestAnimationFrame(() => setTimeout(proceed, 0));
    }
    function beforeSaveClick(event) {
      const button = event.target.closest?.('button');
      if (!button || root.current.contains(button) || !button.matches('[type=submit], [data-saves]')) return;
      if (!guard.current.isPending && !guard.current.isBusy) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      if (guard.current.isPending) applyThen(() => button.click());
    }
    function beforeSubmit(event) {
      if (!guard.current.isPending) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      applyThen(() => event.target.requestSubmit());
    }
    const form = root.current.closest('form');
    document.addEventListener('click', beforeSaveClick, true);
    form?.addEventListener('submit', beforeSubmit, true);
    return () => {
      document.removeEventListener('click', beforeSaveClick, true);
      form?.removeEventListener('submit', beforeSubmit, true);
    };
  }, [apply.run]);

  function scaleOf() {
    return size.width / stage.current.getBoundingClientRect().width;
  }

  function point(event) {
    const rect = stage.current.getBoundingClientRect();
    const scale = size.width / rect.width;
    return { x: (event.clientX - rect.left) * scale, y: (event.clientY - rect.top) * scale };
  }

  function start(event, handle) {
    event.preventDefault();
    event.stopPropagation();
    event.currentTarget.setPointerCapture?.(event.pointerId);
    drag.current = { handle, from: point(event), origin: box };
  }

  function move(event) {
    const current = drag.current;
    if (!current) return;
    const here = point(event);
    if (current.handle === 'new') setBox(boxBetween(current.from, here, size));
    else setBox(dragBox(current.origin, current.handle, here.x - current.from.x, here.y - current.from.y, size));
  }

  function end() {
    if (!drag.current) return;
    drag.current = null;
    setBox(previous =>
      previous && previous.width >= MIN_SIZE && previous.height >= MIN_SIZE ? clampBox(previous, size) : null,
    );
  }

  function nudge(event) {
    const steps = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
    if (!steps) return;
    event.preventDefault();
    const amount = NUDGE * scaleOf() * (event.shiftKey ? 5 : 1);
    const handle = event.altKey ? 'se' : 'move';
    setBox(previous => previous && dragBox(previous, handle, steps[0] * amount, steps[1] * amount, size));
  }

  const percent =
    size && box
      ? {
          left: `${(box.x / size.width) * 100}%`,
          top: `${(box.y / size.height) * 100}%`,
          width: `${(box.width / size.width) * 100}%`,
          height: `${(box.height / size.height) * 100}%`,
        }
      : null;
  // With an earlier crop the whole original is a real change; without one it is the picture as it is.
  const isUnchanged = !box || (initial.current ? sameBox(box, initial.current) : isWholeImage(box, size));

  guard.current = { isPending: !isUnchanged && !apply.isBusy, isBusy: apply.isBusy };

  return (
    <div className="crop-inline" ref={root}>
      <div className="crop-inline-body">
        <p className="hint">
          Drag on the picture to select the part to keep, then move or resize the box. A picture that was cropped before
          shows in full, so you can widen the crop again.
        </p>
        {loadError ? <ErrorNote error={loadError} /> : null}
        {size ? (
          <div
            ref={stage}
            className="crop-stage"
            onPointerDown={event => start(event, 'new')}
            onPointerMove={move}
            onPointerUp={end}
            onPointerCancel={end}
          >
            <img src={imageUrl} alt="" draggable={false} />
            {box ? (
              <div
                className="crop-box"
                style={percent}
                tabIndex={0}
                role="group"
                aria-label={`Crop box ${Math.round(box.width)} by ${Math.round(box.height)} pixels; arrow keys move it, Alt with arrows resizes it`}
                onKeyDown={nudge}
                onPointerDown={event => start(event, 'move')}
              >
                {HANDLES.map(handle => (
                  <span
                    key={handle}
                    className={`crop-handle crop-handle-${handle}`}
                    onPointerDown={event => start(event, handle)}
                  />
                ))}
              </div>
            ) : null}
          </div>
        ) : loadError ? null : (
          <p className="hint">Loading…</p>
        )}
        <p className="hint">
          {box
            ? `${Math.round(box.width)} × ${Math.round(box.height)} px (minimum ${MIN_SIZE})`
            : 'Nothing selected yet.'}
        </p>
        <ErrorNote error={apply.error} />
      </div>
      <div className="crop-inline-actions">
        <button
          type="button"
          className="button button-text"
          onClick={() => setBox(initial.current)}
          disabled={isUnchanged || apply.isBusy}
        >
          Reset
        </button>
        <button type="button" className="button button-text" onClick={onClose} disabled={apply.isBusy}>
          Cancel
        </button>
        <button
          type="button"
          className="button button-primary"
          onClick={apply.run}
          disabled={isUnchanged || apply.isBusy}
        >
          {apply.isBusy ? 'Cropping…' : 'Apply'}
        </button>
      </div>
    </div>
  );
}
