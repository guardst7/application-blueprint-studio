# Working on this generated application

Start with [architecture](docs/ARCHITECTURE.md), the [component catalog](docs/COMPONENT-CATALOG.md) and the [customization guide](docs/CUSTOMIZATION-GUIDE.md). Use the generated source and tests as the reference. Preserve independent facts, units, explicit null semantics and the storage boundaries. Keep SQL in infrastructure and always exercise new queries with a real fixture. Test UI behavior with the platform's native Tk. Use disposable data directories and keep live databases, runtime logs and credentials outside version control.
