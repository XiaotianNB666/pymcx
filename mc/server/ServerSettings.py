# public class DedicatedServerSettings {
#     private final Path source;
#     private DedicatedServerProperties properties;
#
#     public DedicatedServerSettings(final Path source) {
#         this.source = source;
#         this.properties = DedicatedServerProperties.fromFile(source);
#     }
#
#     public DedicatedServerProperties getProperties() {
#         return this.properties;
#     }
#
#     public void forceSave() {
#         this.properties.store(this.source);
#     }
#
#     public DedicatedServerSettings update(final UnaryOperator<DedicatedServerProperties> mutator) {
#         (this.properties = (DedicatedServerProperties)mutator.apply(this.properties)).store(this.source);
#         return this;
#     }
# }
from pathlib import Path
from typing import Callable
from mc.server.property.ServerProperties import DedicatedServerProperties
from mc.server.property.settings import Settings


class ServerSettings:
    def __init__(self, source: Path):
        self.source: Path = source
        self.properties: Settings = DedicatedServerProperties.from_file(source)

    def get_properties(self) -> Settings:
        return self.properties

    def force_save(self):
        self.properties.store(self.source)

    def update(self, mutator: Callable[[Settings], Settings]) -> 'ServerSettings':
        self.properties = mutator(self.properties)
        self.properties.store(self.source)
        return self
