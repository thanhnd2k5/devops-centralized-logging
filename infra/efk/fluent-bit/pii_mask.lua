-- Recursive PII masking filter for Fluent Bit (Lua 5.1 / LuaJIT patterns)

local function mask_string(s)
    if type(s) ~= "string" then
        return s, false
    end
    local orig = s
    -- 1. Bearer Token / JWT (run first so token digits are not matched by phone/card)
    s = string.gsub(s, "Bearer%s+[%w%-%.%_~%+/]+=*", "Bearer [REDACTED_TOKEN]")
    -- 2. Email address
    s = string.gsub(s, "[%w%._%%%+%-]+@[%w%.%-]+%.%a%a+", "[REDACTED_EMAIL]")
    -- 3. 16-digit Card Number (with optional '-' or space separators)
    s = string.gsub(s, "%f[%d]%d%d%d%d[- ]?%d%d%d%d[- ]?%d%d%d%d[- ]?%d%d%d%d%f[%D]", "[REDACTED_CARD]")
    -- 4. Vietnamese Phone Number (0[35789]... or +84[35789]..., optional '-' or space separators)
    s = string.gsub(s, "%+84[- ]?[35789]%d%d[- ]?%d%d%d[- ]?%d%d%d%f[%D]", "[REDACTED_PHONE]")
    s = string.gsub(s, "%+84[- ]?[35789]%d[- ]?%d%d%d[- ]?%d%d%d%d%f[%D]", "[REDACTED_PHONE]")
    s = string.gsub(s, "%f[%d]0[35789]%d%d[- ]?%d%d%d[- ]?%d%d%d%f[%D]", "[REDACTED_PHONE]")
    s = string.gsub(s, "%f[%d]0[35789]%d[- ]?%d%d%d[- ]?%d%d%d%d%f[%D]", "[REDACTED_PHONE]")
    return s, (s ~= orig)
end

local function mask_value(val)
    local vtype = type(val)
    if vtype == "string" then
        return mask_string(val)
    elseif vtype == "number" then
        -- Bare JSON number with a 16-digit integer part, e.g. {"amount": 4111111111111111}:
        -- same rule as Alloy's quoted-replacement stage. The value becomes a string; the
        -- app index template sets index.mapping.ignore_malformed so ES still indexes the doc
        -- when that field is already mapped as long.
        local a = math.abs(val)
        if a >= 1e15 and a < 1e16 then
            return "[REDACTED_CARD]", true
        end
        return val, false
    elseif vtype == "table" then
        local changed = false
        for k, v in pairs(val) do
            local new_v, sub_changed = mask_value(v)
            if sub_changed then
                val[k] = new_v
                changed = true
            end
        end
        return val, changed
    end
    return val, false
end

function mask_pii(tag, timestamp, record)
    local updated, changed = mask_value(record)
    if changed then
        return 2, timestamp, updated
    end
    return 0, timestamp, record
end
