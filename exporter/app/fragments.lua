-- Wrap each fragment div in raw LaTeX markers so one pandoc run can be split per fragment.
function Div(div)
  if div.identifier:match("^frag%d+$") then
    local blocks = { pandoc.RawBlock("latex", "%%FRAGMENT-START " .. div.identifier) }
    for _, block in ipairs(div.content) do
      table.insert(blocks, block)
    end
    table.insert(blocks, pandoc.RawBlock("latex", "%%FRAGMENT-END " .. div.identifier))
    return blocks
  end
end

-- Long identifiers (paths, resource ids, URLs in text) get break opportunities after separators.
local MIN_BREAK_LENGTH = 20
local SEPARATORS = { ["/"] = true, ["."] = true, [":"] = true, ["="] = true, ["_"] = true, ["-"] = true }

local function with_breaks(text)
  local inlines, current = {}, ""
  for character in text:gmatch(utf8.charpattern) do
    current = current .. character
    if SEPARATORS[character] then
      table.insert(inlines, pandoc.Str(current))
      table.insert(inlines, pandoc.RawInline("latex", "\\allowbreak{}"))
      current = ""
    end
  end
  if current ~= "" then
    table.insert(inlines, pandoc.Str(current))
  end
  return inlines
end

function Str(str)
  if utf8.len(str.text) and utf8.len(str.text) >= MIN_BREAK_LENGTH then
    return with_breaks(str.text)
  end
end

function Code(code)
  if utf8.len(code.text) and utf8.len(code.text) >= MIN_BREAK_LENGTH then
    local inlines = { pandoc.RawInline("latex", "\\texttt{") }
    for _, inline in ipairs(with_breaks(code.text)) do
      table.insert(inlines, inline)
    end
    table.insert(inlines, pandoc.RawInline("latex", "}"))
    return inlines
  end
end
