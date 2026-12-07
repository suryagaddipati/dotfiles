return {
  "kawre/leetcode.nvim",
  build = ":TSUpdate html",
  dependencies = {
    "nvim-telescope/telescope.nvim",
    "nvim-lua/plenary.nvim",
    "MunifTanjim/nui.nvim",

    -- optional
    "nvim-treesitter/nvim-treesitter",
    "rcarriga/nvim-notify",
    "nvim-tree/nvim-web-devicons",
  },
  opts = {
    lang = "python3",
    storage = {
      home = vim.fn.expand("~/code/leetcode"),
      cache = vim.fn.stdpath("cache") .. "/leetcode",
    },
    plugins = {
      non_standalone = true,
    },
    console = {
      open_on_runcode = true,
      size = {
        width = "95%",
        height = "80%",
      },
    },
    description = {
      position = "left",
      width = "45%",
      show_stats = true,
    },
    keys = {
      toggle = { "q", "<Esc>" },
      confirm = { "<CR>", "<Space>" },
      reset_testcases = "r",
      use_testcase = "u",
      focus_testcases = "h",
      focus_result = "l",
    },
  },
  config = function(_, opts)
    require("leetcode").setup(opts)
    
    local map = vim.keymap.set
    
    -- Main workflow
    map("n", "<leader>jm", "<cmd>Leet<CR>", { desc = "LeetCode Menu" })
    map("n", "<leader>jl", "<cmd>Leet list<CR>", { desc = "Problem List" })
    map("n", "<leader>jd", "<cmd>Leet daily<CR>", { desc = "Daily Problem" })
    map("n", "<leader>jr", "<cmd>Leet random<CR>", { desc = "Random Problem" })
    map("n", "<leader>jrm", "<cmd>Leet random difficulty=medium<CR>", { desc = "Random Medium Problem" })
    map("n", "<leader>jrh", "<cmd>Leet random difficulty=hard<CR>", { desc = "Random Hard Problem" })

    -- Testing and submission
    map("n", "<leader>jT", "<cmd>Leet test<CR>", { desc = "Test Solution" })
    map("n", "<leader>jS", "<cmd>Leet submit<CR>", { desc = "Submit Solution" })
    map("n", "<leader>jc", "<cmd>Leet console<CR>", { desc = "Open Console" })
    
    -- Problem info and management
    map("n", "<leader>ji", "<cmd>Leet info<CR>", { desc = "Problem Info" })
    map("n", "<leader>jy", "<cmd>Leet yank<CR>", { desc = "Yank Solution" })
    map("n", "<leader>jo", "<cmd>Leet open<CR>", { desc = "Open in Browser" })
    map("n", "<leader>jb", "<cmd>Leet tabs<CR>", { desc = "Problem Tabs" })
    
    -- Code operations
    map("n", "<leader>jz", "<cmd>Leet reset<CR>", { desc = "Reset Code" })
    map("n", "<leader>jf", "<cmd>Leet fold<CR>", { desc = "Fold Imports" })
    map("n", "<leader>jg", "<cmd>Leet lang<CR>", { desc = "Change Language" })
    
    -- UI toggles
    map("n", "<leader>jh", "<cmd>Leet desc toggle<CR>", { desc = "Toggle Description" })
    map("n", "<leader>jj", "<cmd>Leet desc stats<CR>", { desc = "Toggle Stats" })
    
    -- Session management
    map("n", "<leader>jx", "<cmd>Leet exit<CR>", { desc = "Exit LeetCode" })
  end,
}
