-- Preserve the tmux Ctrl-S prefix and prefix-free Alt navigation.
local function prefix(key, action, args)
  rex.bind("ctrl+s>" .. key, action, args)
end

for key, direction in pairs({ h = "left", j = "down", k = "up", l = "right" }) do
  prefix(key, "pane.focus", { direction = direction, wrap = false })
  rex.bind("alt+" .. key, "pane.focus", { direction = direction, wrap = false })
  prefix("shift+" .. key, "pane.resize", { direction = direction, amount = 5 })
  rex.bind("alt+shift+" .. key, "pane.resize", { direction = direction, amount = 5 })
end

prefix("c", "client.tab.new")
prefix("n", "client.tab.next")
prefix("p", "client.tab.previous")
prefix(",", "client.tab.rename")
prefix("shift+x", "client.tab.close")
prefix("shift+,", "client.tab.move", { direction = "backward" })
prefix("shift+.", "client.tab.move", { direction = "forward" })
prefix("v", "pane.split", { direction = "right" })
prefix("s", "pane.split", { direction = "down" })
prefix("shift+\\", "pane.split", { direction = "right" })
prefix("-", "pane.split", { direction = "down" })
prefix("x", "pane.close")
prefix("z", "pane.zoom")
prefix("shift+1", "pane.move_to_new_tab")
prefix("shift+2", "pane.move_to_tab")
prefix("shift+s", "session.new")
prefix("shift+n", "session.new")
prefix("shift+r", "session.rename")
prefix("w", "session.switch")
prefix("shift+w", "session.switch")
prefix("f", "client.palette.toggle")
prefix("r", "client.config.reload")
prefix("enter", "pane.copy_mode.enter")
prefix("shift+p", "pane.paste")
-- Match tmux's Ctrl-S then Ctrl-A: send the prefix to the terminal.
prefix("ctrl+a", "pane.send_key", { key = "ctrl+s" })
prefix("ctrl+l", "pane.send_key", { key = "ctrl+l" })

rex.bind("alt+c", "client.tab.new")
rex.bind("alt+n", "client.tab.next")
rex.bind("alt+p", "client.tab.previous")
rex.bind("alt+z", "pane.zoom")
rex.bind("alt+x", "pane.close")
rex.bind("alt+\\", "pane.split", { direction = "right" })
rex.bind("alt+-", "pane.split", { direction = "down" })
rex.bind("alt+s", "session.switch")
rex.bind("alt+m", "session.switch")
rex.bind("alt+w", "session.switch")
for index = 1, 9 do
  rex.bind("alt+" .. index, "client.tab.goto", { index = index })
end
-- Keep Rex's native copy-mode keys and native Cmd-C/Cmd-V clipboard handling.
-- Layout cycling, synchronized panes, last-window, and F12 passthrough are
-- deliberately left unbound: they do not have equivalent verified actions.
