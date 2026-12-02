return {
    "petertriho/nvim-scrollbar",
    event = "BufReadPost",
    config = function()
        local p = vim.g.stylix_palette
        -- v2 config schema: setup() rejects unknown keys, see
        -- https://github.com/petertriho/nvim-scrollbar/blob/main/docs/configuration.md
        require("scrollbar").setup({
            -- Keyed form adds to the defaults (prompt, TelescopePrompt, noice, …).
            exclude = {
                filetypes = { notify = true, NvimTree = true, ["neo-tree"] = true },
            },
            marks = {
                Search = { highlight = { fg = p.base09 } },
                Error  = { highlight = { fg = p.base08 } },
                Warn   = { highlight = { fg = p.base0A } },
                Info   = { highlight = { fg = p.base0D } },
                Hint   = { highlight = { fg = p.base0C } },
                Misc   = { highlight = { fg = p.base0E } },
            },
            scrollbar = {
                thumb = { highlight = { bg = p.base02 } },
            },
        })
    end,
}
