"""Teach Peersive about your own tools: which apps and sites belong to which category, plus a blocking pack of your own."""


def register(api):
    api.set_title("My work tools")
    api.add_category_rules({
        "jira.mycompany.com": "Business",
        "wiki.mycompany.com": "Business",
        "Figma": "Design & Creativity",
        "Obsidian": "Productivity",
    })
    api.add_pack("slackoff", "Slack-off sites", ["9gag", "buzzfeed", "boredpanda"], "Funny things that eat the afternoon", icon="tag")
