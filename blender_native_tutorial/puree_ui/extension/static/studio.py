"""Declarative library and optional author context. Uses the same Puree runtime."""
import excam_puree_bridge as bridge

def text(node,value):
    value=str(value)
    if node.text!=value:
        node.text=value
        node.mark_dirty()

class Studio:
    def __init__(self,app):
        self.window=app.theme.root.window
        self.body=self.window.body
        self.author=self.body.author
        self.signature=None
        self.review_visible=None
        self.window.header.close.click.append(lambda _:bridge.send('CLOSE'))
        self.author.drop.click.append(lambda _:bridge.send('STUDIO_BROWSE'))
        self.author.context.click.append(lambda _:bridge.send('STUDIO_CONTEXT'))
        self.author.action.click.append(lambda _:bridge.send('STUDIO_GENERATE'))
        self.author.review.click.append(lambda _:bridge.send('STUDIO_REVIEW'))

    def dispose(self):pass

    def sync(self,state):
        records=state['entries']
        selected=state.get('selected')
        sig=(selected,tuple((e['id'],e['title'],e['status'],e.get('thumbnail')) for e in records))
        if sig!=self.signature:
            cards=self.body.library.cards
            cards.clear_children()
            for e in records:
                card=cards.add_child('[library_card]',id='model_'+e['id'].replace('-','_'))
                text(card.title,e['title'])
                text(card.status,'Play tutorial' if e['status']=='ready' else e['status'])
                if e.get('thumbnail'):
                    card.thumb.img=e['thumbnail']
                    text(card.thumb,'')
                    card.thumb.mark_dirty()
                else:text(card.thumb,'▶' if e['status']=='ready' else '◇')
                card.set_property('border-color','#426e84' if e['id']==selected else '#d9e0e5')
                card.mark_dirty()
                card.click.append(lambda _,ident=e['id']:bridge.send('STUDIO_SELECT',ident))
            cards.mark_dirty()
            self.signature=sig
        entry=next((e for e in records if e['id']==selected),None)
        text(self.author.selected,entry['title'] if entry else 'No model selected')
        text(self.author.context,(entry.get('context') or 'Add design goals, constraints or teaching notes...') if entry else 'Add design goals, constraints or teaching notes...')
        status=entry['status'] if entry else ''
        label={'ready':'Play tutorial','generating':'Generating…','analyzing':'Analyzing…','draft':'Regenerate draft'}.get(status,'Generate tutorial')
        text(self.author.action,label)
        review_visible=bool(entry and entry.get('draft'))
        if self.review_visible!=review_visible:
            self.author.review.set_property('display','flex' if review_visible else 'none')
            self.author.review.mark_dirty()
            self.review_visible=review_visible
        text(self.author.status,state.get('message',''))

def main(self,app):
    studio=Studio(app)
    bridge.bind(studio)
    studio.sync(bridge.state())
    return app
