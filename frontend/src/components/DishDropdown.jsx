import { useEffect, useMemo, useRef, useState } from "react";
import { ChevronDown, Search } from "lucide-react";

/**
 * Searchable select. The text box only FILTERS the list that came from the database;
 * a value can only be chosen by clicking / pressing Enter on one of those options,
 * so a free-text dish name can never be submitted. `value` is a dish_id.
 */
export default function DishDropdown({ dishes, value, onChange, disabled, id = "dish-select" }) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const wrap = useRef(null);
  const selected = dishes.find((d) => d.dish_id === value);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? dishes.filter((d) => d.dish_name.toLowerCase().includes(q)) : dishes;
  }, [dishes, query]);

  useEffect(() => {
    const close = (e) => { if (wrap.current && !wrap.current.contains(e.target)) { setOpen(false); setQuery(""); } };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);
  useEffect(() => setActive(0), [query, open]);

  const choose = (d) => { onChange(d.dish_id); setOpen(false); setQuery(""); };
  const onKey = (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setOpen(true); setActive((a) => Math.min(a + 1, filtered.length - 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
    else if (e.key === "Enter") { e.preventDefault(); if (open && filtered[active]) choose(filtered[active]); else setOpen(true); }
    else if (e.key === "Escape") { setOpen(false); setQuery(""); }
  };

  return (
    <div className="dropdown" ref={wrap}>
      <div className={"dropdown-box" + (open ? " open" : "") + (disabled ? " disabled" : "")} onClick={() => !disabled && setOpen(true)}>
        <Search size={18} className="dropdown-icon" />
        <input
          id={id}
          role="combobox"
          aria-expanded={open}
          aria-controls={`${id}-list`}
          autoComplete="off"
          disabled={disabled}
          value={open ? query : selected ? selected.dish_name : ""}
          placeholder={open ? "Type to search the dishes below…" : "Select a dish"}
          onFocus={() => setOpen(true)}
          onChange={(e) => { setQuery(e.target.value); setOpen(true); }}
          onKeyDown={onKey}
        />
        <ChevronDown size={18} className="dropdown-icon" />
      </div>
      {open && (
        <ul className="dropdown-list" id={`${id}-list`} role="listbox">
          {filtered.length === 0 && <li className="dropdown-empty">No available dish matches “{query}”.</li>}
          {filtered.map((d, i) => (
            <li key={d.dish_id} role="option" aria-selected={d.dish_id === value}
                className={(i === active ? "active " : "") + (d.dish_id === value ? "selected" : "")}
                onMouseEnter={() => setActive(i)} onMouseDown={(e) => { e.preventDefault(); choose(d); }}>
              <span>{d.dish_name}</span>
              <small>{d.state_name}</small>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
