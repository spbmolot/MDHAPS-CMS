'use client';

import { useEditor, EditorContent, Editor as TiptapEditor } from '@tiptap/react';
import StarterKit from '@tiptap/starter-kit';
import Image from '@tiptap/extension-image';
import Link from '@tiptap/extension-link';
import Placeholder from '@tiptap/extension-placeholder';
import TextAlign from '@tiptap/extension-text-align';
import Underline from '@tiptap/extension-underline';
import { useCallback, useEffect, useState } from 'react';
import {
  AlignCenter,
  AlignLeft,
  AlignRight,
  Bold,
  Code,
  Heading1,
  Heading2,
  Heading3,
  Image as ImageIcon,
  Italic,
  Link2,
  Link2Off,
  List,
  ListOrdered,
  Quote,
  Redo2,
  Strikethrough,
  Underline as UnderlineIcon,
  Undo2,
} from 'lucide-react';
import { useT } from '@/lib/i18n';

interface EditorProps {
  readOnly?: boolean;
  id: string;
  label: string;
  invalid: boolean;
  content: string;
  onChange: (html: string) => void;
  placeholder?: string;
}

function ToolbarButton({
  onClick,
  active = false,
  disabled = false,
  title,
  children,
}: {
  onClick: () => void;
  active?: boolean;
  disabled?: boolean;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      title={title}
      aria-label={title}
      className={`rounded-lg p-2 transition-colors disabled:opacity-30 sm:p-1.5 ${
        active
          ? 'bg-primary/15 text-primary'
          : 'text-muted hover:text-foreground hover:bg-foreground/5'
      }`}
    >
      {children}
    </button>
  );
}

const iconClass = 'w-4 h-4';

const MenuBar = ({ editor }: { editor: TiptapEditor | null }) => {
  const t = useT();
  const [showLinkInput, setShowLinkInput] = useState(false);
  const [linkUrl, setLinkUrl] = useState('');

  const addImage = useCallback(() => {
    if (!editor) return;
    const url = window.prompt(t('editor.imageUrlPrompt'));
    if (url) {
      editor.chain().focus().setImage({ src: url }).run();
    }
  }, [editor, t]);

  const setLink = useCallback(() => {
    if (!editor) return;
    if (linkUrl) {
      editor.chain().focus().extendMarkRange('link').setLink({ href: linkUrl }).run();
      setLinkUrl('');
      setShowLinkInput(false);
    }
  }, [editor, linkUrl]);

  const removeLink = useCallback(() => {
    if (!editor) return;
    editor.chain().focus().unsetLink().run();
  }, [editor]);

  if (!editor) return null;

  const divider = <div className="mx-1 h-5 w-px bg-border" />;

  return (
    <div className="flex flex-wrap items-center gap-0.5 rounded-t-xl border-b border-border bg-surface-muted/50 p-2">
      {/* Text formatting */}
      <ToolbarButton
        onClick={() => editor.chain().focus().toggleBold().run()}
        active={editor.isActive('bold')}
        title={t('editor.bold')}
      >
        <Bold className={iconClass} />
      </ToolbarButton>
      <ToolbarButton
        onClick={() => editor.chain().focus().toggleItalic().run()}
        active={editor.isActive('italic')}
        title={t('editor.italic')}
      >
        <Italic className={iconClass} />
      </ToolbarButton>
      <ToolbarButton
        onClick={() => editor.chain().focus().toggleUnderline().run()}
        active={editor.isActive('underline')}
        title={t('editor.underline')}
      >
        <UnderlineIcon className={iconClass} />
      </ToolbarButton>
      <ToolbarButton
        onClick={() => editor.chain().focus().toggleStrike().run()}
        active={editor.isActive('strike')}
        title={t('editor.strikethrough')}
      >
        <Strikethrough className={iconClass} />
      </ToolbarButton>

      {divider}

      {/* Headings */}
      <ToolbarButton
        onClick={() => editor.chain().focus().toggleHeading({ level: 1 }).run()}
        active={editor.isActive('heading', { level: 1 })}
        title={t('editor.heading1')}
      >
        <Heading1 className={iconClass} />
      </ToolbarButton>
      <ToolbarButton
        onClick={() => editor.chain().focus().toggleHeading({ level: 2 }).run()}
        active={editor.isActive('heading', { level: 2 })}
        title={t('editor.heading2')}
      >
        <Heading2 className={iconClass} />
      </ToolbarButton>
      <ToolbarButton
        onClick={() => editor.chain().focus().toggleHeading({ level: 3 }).run()}
        active={editor.isActive('heading', { level: 3 })}
        title={t('editor.heading3')}
      >
        <Heading3 className={iconClass} />
      </ToolbarButton>

      {divider}

      {/* Lists */}
      <ToolbarButton
        onClick={() => editor.chain().focus().toggleBulletList().run()}
        active={editor.isActive('bulletList')}
        title={t('editor.bulletList')}
      >
        <List className={iconClass} />
      </ToolbarButton>
      <ToolbarButton
        onClick={() => editor.chain().focus().toggleOrderedList().run()}
        active={editor.isActive('orderedList')}
        title={t('editor.numberedList')}
      >
        <ListOrdered className={iconClass} />
      </ToolbarButton>

      {divider}

      {/* Alignment */}
      <ToolbarButton
        onClick={() => editor.chain().focus().setTextAlign('left').run()}
        active={editor.isActive({ textAlign: 'left' })}
        title={t('editor.alignLeft')}
      >
        <AlignLeft className={iconClass} />
      </ToolbarButton>
      <ToolbarButton
        onClick={() => editor.chain().focus().setTextAlign('center').run()}
        active={editor.isActive({ textAlign: 'center' })}
        title={t('editor.alignCenter')}
      >
        <AlignCenter className={iconClass} />
      </ToolbarButton>
      <ToolbarButton
        onClick={() => editor.chain().focus().setTextAlign('right').run()}
        active={editor.isActive({ textAlign: 'right' })}
        title={t('editor.alignRight')}
      >
        <AlignRight className={iconClass} />
      </ToolbarButton>

      {divider}

      {/* Quote & Code */}
      <ToolbarButton
        onClick={() => editor.chain().focus().toggleBlockquote().run()}
        active={editor.isActive('blockquote')}
        title={t('editor.quote')}
      >
        <Quote className={iconClass} />
      </ToolbarButton>
      <ToolbarButton
        onClick={() => editor.chain().focus().toggleCodeBlock().run()}
        active={editor.isActive('codeBlock')}
        title={t('editor.codeBlock')}
      >
        <Code className={iconClass} />
      </ToolbarButton>

      {divider}

      {/* Link */}
      {showLinkInput ? (
        <div className="flex max-w-full flex-wrap items-center gap-1">
          <input
            type="url"
            value={linkUrl}
            onChange={(e) => setLinkUrl(e.target.value)}
            placeholder="https://..."
            className="px-2 py-1 bg-background border border-border rounded-md text-foreground text-sm w-44 max-w-full focus:outline-none focus:border-primary focus:ring-1 focus:ring-ring"
            onKeyDown={(e) => e.key === 'Enter' && setLink()}
          />
          <button
            type="button"
            onClick={setLink}
            className="px-2 py-1 rounded-md bg-primary text-primary-foreground text-xs font-medium hover:bg-primary-hover transition-colors"
          >
            {t('common.add')}
          </button>
          <button
            type="button"
            onClick={() => setShowLinkInput(false)}
            className="px-2 py-1 rounded-md bg-foreground/5 text-foreground text-xs hover:bg-foreground/10 transition-colors"
          >
            {t('common.cancel')}
          </button>
        </div>
      ) : (
        <>
          <ToolbarButton
            onClick={() => setShowLinkInput(true)}
            active={editor.isActive('link')}
            title={t('editor.addLink')}
          >
            <Link2 className={iconClass} />
          </ToolbarButton>
          {editor.isActive('link') && (
            <ToolbarButton onClick={removeLink} title={t('editor.removeLink')}>
              <span className="text-danger inline-flex">
                <Link2Off className={iconClass} />
              </span>
            </ToolbarButton>
          )}
        </>
      )}

      {/* Image */}
      <ToolbarButton onClick={addImage} title={t('editor.addImage')}>
        <ImageIcon className={iconClass} />
      </ToolbarButton>

      {divider}

      {/* Undo/Redo */}
      <ToolbarButton
        onClick={() => editor.chain().focus().undo().run()}
        disabled={!editor.can().undo()}
        title={t('editor.undo')}
      >
        <Undo2 className={iconClass} />
      </ToolbarButton>
      <ToolbarButton
        onClick={() => editor.chain().focus().redo().run()}
        disabled={!editor.can().redo()}
        title={t('editor.redo')}
      >
        <Redo2 className={iconClass} />
      </ToolbarButton>
    </div>
  );
};

export default function Editor({
  readOnly = false,
  id,
  label,
  invalid,
  content,
  onChange,
  placeholder,
}: EditorProps) {
  const t = useT();
  const editor = useEditor({
    editable: !readOnly,
    extensions: [
      StarterKit,
      Underline,
      Image,
      Link.configure({
        openOnClick: false,
      }),
      Placeholder.configure({
        placeholder: placeholder ?? t('editor.placeholder'),
      }),
      TextAlign.configure({
        types: ['heading', 'paragraph'],
      }),
    ],
    content,
    onUpdate: ({ editor }) => {
      onChange(editor.getHTML());
    },
    editorProps: {
      attributes: {
        id,
        role: 'textbox',
        'aria-label': label,
        'aria-multiline': 'true',
        'aria-invalid': String(invalid),
        ...(invalid ? { 'aria-describedby': `${id}-error` } : {}),
        class: 'max-w-none',
      },
    },
  });

  useEffect(() => {
    if (editor && editor.isEditable === readOnly) editor.setEditable(!readOnly, false);
  }, [editor, readOnly]);

  // A translation action may replace HTML while this editor is mounted.
  useEffect(() => {
    if (editor && editor.getHTML() !== content) editor.commands.setContent(content, false);
  }, [content, editor]);

  return (
    <div className="bg-surface border border-border-strong rounded-xl overflow-hidden transition-colors focus-within:border-primary focus-within:ring-2 focus-within:ring-ring">
      {!readOnly && <MenuBar editor={editor} />}
      <EditorContent editor={editor} />
    </div>
  );
}
