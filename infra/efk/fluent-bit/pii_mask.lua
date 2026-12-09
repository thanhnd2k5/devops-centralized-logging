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
    -- 4. Vietnamese Phone Number (10 digits starting with 03/05/07/08/09)
    s = string.gsub(s, "%f[%d]0[35789]%d%d%d%d%d%d%d%d%f[%D]", "[REDACTED_PHONE]")
    return s, (s ~= orig)
end

local function mask_value(val)
    local vtype = type(val)
    if vtype == "string" then
        return mask_string(val)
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
