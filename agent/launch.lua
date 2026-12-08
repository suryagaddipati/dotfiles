-- Launch the Rex LLM agent in a new terminal split of the current session.
-- Usage:  rex do agent/launch.lua
-- Optional args:  REX_AGENT_TASK="..."  REX_AGENT_MODEL="..."
local agent_dir = os.getenv("REX_AGENT_DIR") or (os.getenv("HOME") .. "/code/dotfiles/agent")
local cmd = "cd " .. agent_dir .. " && python3 rex_agent.py"
local model = rex.args["REX_AGENT_MODEL"]
local task = rex.args["REX_AGENT_TASK"]
if model then cmd = cmd .. " --model " .. model end
if task then cmd = cmd .. " --task " .. string.format("%q", task) end

local split, err = rex.session.new_split{
  direction = "vertical",
  side      = "after",
  focus     = true,
  layout    = rex.layout.block{
    flavor  = "com.superlogical.terminal.shell",
    options = {
      command = { "sh", "-c", cmd },
      exit    = { on_completion = false },
    },
  },
}
if err ~= nil then error(err, 0) end

return { block_id = split.block_ids[1] }
