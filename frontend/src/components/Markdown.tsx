import DOMPurify from "dompurify";

interface MarkdownProps {
  text: string;
  /**
   * Off, a link shows as its words: a model wrote the address and nothing
   * checked it. In the chat only the page's own notices turn it on.
   */
  links?: boolean;
  className?: string;
}

/**
 * The composer writes prose, not HTML, but it does use markdown-lite for
 * emphasis and the occasional link. Anything else is escaped by the sanitizer.
 */
export function Markdown({ text, links = false, className }: MarkdownProps) {
  const html = DOMPurify.sanitize(
    text
      .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
      .replace(
        /\[(.*?)\]\((.*?)\)/g,
        links
          ? '<a href="$2" target="_blank" rel="noopener noreferrer" class="text-pink-text hover:underline">$1</a>'
          : "$1",
      ),
    links
      ? { ALLOWED_TAGS: ["strong", "a"], ALLOWED_ATTR: ["href", "target", "rel", "class"] }
      : { ALLOWED_TAGS: ["strong"], ALLOWED_ATTR: [] },
  );

  return <div className={className} dangerouslySetInnerHTML={{ __html: html }} />;
}
