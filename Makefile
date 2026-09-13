.PHONY: git

# Delegate to the GitHub repo root (ResponsibleAILabs/).
git:
	@$(MAKE) -C .. git MSG="$(MSG)"
