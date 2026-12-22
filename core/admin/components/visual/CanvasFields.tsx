'use client';

import { useEffect, useLayoutEffect, useRef } from 'react';
import { EditorContent, useEditor } from '@tiptap/react';
import StarterKit from '@tiptap/starter-kit';
import Image from '@tiptap/extension-image';
import Link from '@tiptap/extension-link';
import TextAlign from '@tiptap/extension-text-align';
import Underline from '@tiptap/extension-underline';
import { mediaUrl } from '@/lib/media';
import styles from './Canvas.module.css';

export function text(value: unknown) {
  return typeof value === 'string' ? value : '';
}

export function imageUrl(value: unknown) {
  const path = text(value).trim();
  if (!path || /[\\\r\n\t]/.test(path)) return '';
  if (/^\/(?!\/)/.test(path)) return mediaUrl(path);
  if (!/^https?:\/\//i.test(path)) return '';
  try {
    return new URL(path).href;
  } catch {
    return '';
  }
}

type Field = {
  value: string;
  label: string;
  path: string;
  change?: (next: string) => void;
};

// The browser owns the live text node. Replacing it on every keystroke moves the
// caret to the start, notably when composing Chinese or Japanese characters.
export function Inline({ value, label, path, change }: Field) {
  const ref = useRef<HTMLSpanElement>(null);
  useLayoutEffect(() => {
    const node = ref.current;
    if (!node || node.textContent === value) return;
    node.textContent = value;
    if (document.activeElement === node) {
      window.getSelection()?.collapse(node, node.childNodes.length);
    }
  }, [value, change]);
  if (!change) return <>{value}</>;
  return (
    <span
      ref={ref}
      className={styles.inline}
      data-visual-field={path}
      data-placeholder={label}
      aria-label={label + ' · ' + path}
      role="textbox"
      contentEditable="plaintext-only"
      onInput={(event) => change(event.currentTarget.textContent ?? '')}
      onKeyDown={(event) => {
        if (event.key === 'Enter' && !event.nativeEvent.isComposing && !path.endsWith('text')) {
          event.preventDefault();
          event.currentTarget.blur();
        }
      }}
    />
  );
}

// Parse rich content through the same Tiptap schema as the form editor. The node
// view resolves uploaded media only for display, without rewriting stored URLs.
const canvasImage = Image.extend({
  addNodeView() {
    return ({ node }) => {
      const dom = document.createElement('img');
      const src = imageUrl(node.attrs.src);
      dom.alt = text(node.attrs.alt);
      dom.referrerPolicy = 'no-referrer';
      dom.draggable = false;
      if (src) dom.src = src;
      return { dom };
    };
  },
});
const extensions = [
  StarterKit.configure({ history: false }),
  Underline,
  canvasImage,
  Link.configure({ openOnClick: false, autolink: false }),
  TextAlign.configure({ types: ['heading', 'paragraph'] }),
];

export function CanvasRichText({ value, change, label, path }: Field) {
  const editable = !!change;
  const editor = useEditor(
    {
      immediatelyRender: false,
      shouldRerenderOnTransaction: false,
      extensions,
      content: value,
      editable,
      onUpdate: ({ editor: instance }) => change?.(instance.getHTML()),
      editorProps: {
        attributes: editable
          ? {
              role: 'textbox',
              'aria-label': label + ' · ' + path,
              'aria-multiline': 'true',
              'data-visual-field': path,
            }
          : { tabindex: '-1' },
      },
    },
    [editable]
  );
  useEffect(() => {
    if (editor && editor.getHTML() !== value) editor.commands.setContent(value, false);
  }, [value, editor]);
  return (
    <div
      className={styles.rich + ' prose'}
      onClickCapture={(event) => {
        if ((event.target as Element).closest('a')) event.preventDefault();
      }}
      onAuxClickCapture={(event) => event.preventDefault()}
      onDragStartCapture={(event) => event.preventDefault()}
    >
      <EditorContent editor={editor} />
    </div>
  );
}
