import { useRef, useState } from "react";

import { Button, CaseText, Panel } from "../components/ui";
import { toggle } from "./useDraft";

export default function Evidence({ items, draft, setDraft }) {
  const [openId, setOpenId] = useState(items[0]?.id);
  const open = items.find((e) => e.id === openId);
  const reader = useRef(null);
  const marked = (id) => draft.evidence_ids.includes(id);

  return (
    <div className="grid gap-5 lg:grid-cols-[20rem_1fr]">
      <div>
        <p className="mb-3 text-sm text-muted">
          Mark the items that explain the problem. You will cite them in your recommendation, and items that do not help
          cost marks.
        </p>
        <ul className="space-y-2">
          {items.map((e) => (
            <li key={e.id}>
              <button
                type="button"
                aria-pressed={e.id === openId}
                onClick={() => {
                  setOpenId(e.id);
                  // On narrow screens the text sits below the list.
                  if (!window.matchMedia("(min-width: 64rem)").matches) reader.current?.scrollIntoView();
                }}
                className="w-full rounded-md border border-line bg-surface px-4 py-3 text-left hover:border-brand aria-pressed:border-brand aria-pressed:ring-1 aria-pressed:ring-brand"
              >
                <span className={`font-semibold ${marked(e.id) ? "highlighter" : ""}`}>{e.title}</span>
                <span className="mt-0.5 block text-sm text-muted">
                  {e.type}
                  {marked(e.id) && ", marked as evidence"}
                </span>
              </button>
            </li>
          ))}
        </ul>
      </div>
      <div ref={reader} className="self-start">
        {open && (
          <Panel>
            <div className="mb-5 flex flex-wrap items-start justify-between gap-3 border-b border-line pb-4">
              <div>
                <h2 className="text-xl">
                  <span className={marked(open.id) ? "highlighter" : ""}>{open.title}</span>
                </h2>
                <p className="text-sm text-muted">{open.type}</p>
              </div>
              <Button
                look="secondary"
                aria-pressed={marked(open.id)}
                onClick={() => setDraft({ evidence_ids: toggle(draft.evidence_ids, open.id) })}
              >
                {marked(open.id) ? "Remove mark" : "Mark as evidence"}
              </Button>
            </div>
            <CaseText text={open.content} />
          </Panel>
        )}
      </div>
    </div>
  );
}
